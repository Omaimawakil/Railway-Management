# app/routes/tasks.py
import logging

from fastapi import APIRouter, Query, Depends

from app.database import db
from app.services import alert_service, data_service
from app.services.data_service import update_task_status
from app.schemas.task import Task, TaskStatusUpdate, UrgentTaskPage
from app.auth.dependencies import get_current_user, has_role, require_roles
from app.exceptions import NotFoundError, ForbiddenError
from app.utils.validators import ensure_section_exists

logger = logging.getLogger(__name__)
router = APIRouter()

DEPT_ROLE = "Engineering/S&T/TRD"


@router.get("/tasks/urgent", response_model=UrgentTaskPage)
async def read_urgent_tasks(
    section_id: str | None = Query(None),
    department: str | None = Query(None),
    overdue_only: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    """Most urgent open tasks first. Department users only ever see their own department."""
    if has_role(current_user, DEPT_ROLE):
        if not current_user.get("department"):
            raise ForbiddenError("Your account has no department assigned")
        department = current_user["department"]  # ignore any client-supplied filter

    await ensure_section_exists(db, section_id)
    return await data_service.get_urgent_tasks(
        department=department,
        section_id=section_id,
        overdue_only=overdue_only,
        skip=skip,
        limit=limit,
    )


@router.get("/tasks/{task_id}", response_model=Task)
async def read_task(task_id: str, current_user: dict = Depends(get_current_user)):
    task = await data_service.get_task_by_id(task_id)
    if not task:
        raise NotFoundError("Task", task_id)
    return task


@router.patch("/tasks/{task_id}/status")
async def patch_task_status(
    task_id: str,
    body: TaskStatusUpdate,
    current_user: dict = Depends(require_roles(DEPT_ROLE, "Admin")),
):
    task = await data_service.get_task_by_id(task_id)
    if not task:
        raise NotFoundError("Task", task_id)

    # A department user may only update tasks belonging to their own department.
    if has_role(current_user, DEPT_ROLE) and task.get("department") != current_user.get("department"):
        raise ForbiddenError("You can only update tasks of your own department")

    matched, modified = await update_task_status(db, task_id, body.status)
    if body.status in ("Completed", "Cancelled"):
        await alert_service.resolve_for_reference(db, task_id)
    logger.info(
        "Task '%s' status set to '%s' by %s (modified=%s)",
        task_id, body.status, current_user.get("user_id"), modified > 0,
    )
    return {"task_id": task_id, "new_status": body.status, "modified": modified > 0}


@router.get("/tasks")
async def read_tasks(
    section_id: str | None = Query(None),
    department: str | None = Query(None),
    severity: str | None = Query(None),
    is_overdue: bool | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    current_user: dict = Depends(get_current_user),
):
    await ensure_section_exists(db, section_id)
    return await data_service.get_tasks(
        section_id=section_id,
        department=department,
        severity=severity,
        is_overdue=is_overdue,
        skip=skip,
        limit=limit,
    )
