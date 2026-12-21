import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from app.auth.dependencies import get_current_user, has_role, require_roles
from app.database import db
from app.exceptions import ForbiddenError, NotFoundError
from app.schemas.alert import Alert, AlertRefreshResult, AlertStatus
from app.services import alert_service
from app.utils.validators import ensure_section_exists

logger = logging.getLogger(__name__)
router = APIRouter()

DEPT_ROLE = "Engineering/S&T/TRD"


@router.get("/alerts", response_model=List[Alert])
async def alerts(
    section_id: Optional[str] = Query(default=None),
    status: Optional[AlertStatus] = Query(default=None, description="Default: Open + Acknowledged"),
    alert_type: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: dict = Depends(get_current_user),
):
    department = None
    if has_role(current_user, DEPT_ROLE):
        department = current_user.get("department")
        if not department:
            raise ForbiddenError("Your account has no department assigned")

    await ensure_section_exists(db, section_id)
    return await alert_service.list_alerts(
        db, section_id=section_id, status=status, alert_type=alert_type,
        severity=severity, department=department, skip=skip, limit=limit,
    )


@router.post("/alerts/refresh", response_model=AlertRefreshResult)
async def refresh_alerts(current_user: dict = Depends(require_roles("Planner", "Admin"))):
    """Create any missing alerts from current data. Safe to call repeatedly."""
    result = await alert_service.refresh_alerts(db)
    logger.info("Alerts refreshed by %s: %s", current_user.get("user_id"), result)
    return result


@router.post("/alerts/{alert_id}/acknowledge", response_model=Alert)
async def acknowledge_alert(
    alert_id: str,
    current_user: dict = Depends(require_roles("Planner", "Admin", DEPT_ROLE)),
):
    alert = await alert_service.get_alert(db, alert_id)
    if not alert:
        raise NotFoundError("Alert", alert_id)

    if has_role(current_user, DEPT_ROLE) and current_user.get("department") not in alert.get("departments", []):
        raise ForbiddenError("You can only acknowledge alerts for your own department")

    updated = await alert_service.acknowledge_alert(db, alert_id, current_user["user_id"])
    logger.info("Alert '%s' acknowledged by %s", alert_id, current_user.get("user_id"))
    return updated
