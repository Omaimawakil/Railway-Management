import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from app.auth.dependencies import get_current_user, require_roles
from app.database import db
from app.schemas.plan import OptimizeRequest, PlanOut, ReplanRequest
from app.services import optimization_service
from app.utils.validators import ensure_section_exists

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/optimize", response_model=PlanOut)
async def optimize(body: OptimizeRequest, current_user: dict = Depends(require_roles("Planner", "Admin"))):
    """Generate Plan A / B / C for a section and save it."""
    await ensure_section_exists(db, body.section_id)
    return await optimization_service.optimize(db, body.model_dump(), current_user["user_id"])


@router.post("/replan", response_model=PlanOut)
async def replan(body: ReplanRequest, current_user: dict = Depends(require_roles("Planner", "Admin"))):
    """Re-plan after a changed condition. The old plan is marked Superseded and a new plan is saved."""
    return await optimization_service.replan(db, body.model_dump(), current_user["user_id"])


@router.get("/plans", response_model=List[PlanOut])
async def list_plans(
    section_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None, pattern="^(Generated|Superseded)$"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    await ensure_section_exists(db, section_id)
    return await optimization_service.list_plans(db, section_id, status, skip, limit)


@router.get("/plans/{plan_id}", response_model=PlanOut)
async def read_plan(plan_id: str, current_user: dict = Depends(get_current_user)):
    return await optimization_service.get_plan(db, plan_id)
