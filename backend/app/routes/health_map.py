from fastapi import APIRouter, Depends, Query

from app.auth.dependencies import get_current_user, has_role
from app.database import db
from app.exceptions import ForbiddenError
from app.schemas.health_map import HealthMap, HealthStatus
from app.services import health_service

router = APIRouter()

DEPT_ROLE = "Engineering/S&T/TRD"


@router.get("/health-map", response_model=HealthMap)
async def health_map(
    division: str | None = Query(None),
    department: str | None = Query(None),
    status: HealthStatus | None = Query(None),
    current_user: dict = Depends(get_current_user),
):
    """Risk level of every section, worst first. Department users see their own department's work only."""
    if has_role(current_user, DEPT_ROLE):
        if not current_user.get("department"):
            raise ForbiddenError("Your account has no department assigned")
        department = current_user["department"]
    return await health_service.get_health_map(db, division=division, department=department, status=status)
