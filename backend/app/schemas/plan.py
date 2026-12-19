from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

Department = Literal["Engineering", "S&T", "TRD"]
ALL_DEPARTMENTS: List[str] = ["Engineering", "S&T", "TRD"]
HORIZON_DAYS = {"Daily": 1, "Weekly": 7, "Monthly": 30}
MAX_SPAN_DAYS = 31


def _naive(dt: Optional[datetime]) -> Optional[datetime]:
    """Plant-local clock, same as the train data: drop any timezone marker."""
    return dt.replace(tzinfo=None) if dt is not None and dt.tzinfo else dt


class OptimizeRequest(BaseModel):
    section_id: str
    planning_horizon: Literal["Daily", "Weekly", "Monthly"] = "Weekly"
    departments: List[Department] = Field(default_factory=lambda: list(ALL_DEPARTMENTS))
    start_date: datetime
    end_date: Optional[datetime] = None     # exclusive; defaults to start + 1 / 7 / 30 days
    objective: Literal["maximize_maintenance_value"] = "maximize_maintenance_value"

    @field_validator("start_date", "end_date")
    @classmethod
    def _strip_tz(cls, v):
        return _naive(v)

    @model_validator(mode="after")
    def _check(self):
        if not self.departments:
            raise ValueError("departments must contain at least one department")
        self.departments = list(dict.fromkeys(self.departments))
        if self.end_date is None:
            self.end_date = self.start_date + timedelta(days=HORIZON_DAYS[self.planning_horizon])
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date")
        if self.end_date - self.start_date > timedelta(days=MAX_SPAN_DAYS):
            raise ValueError(f"planning window cannot be longer than {MAX_SPAN_DAYS} days")
        return self


class ReplanRequest(BaseModel):
    plan_id: str
    trigger: Literal["late_train", "resource_unavailable", "emergency_task", "higher_overrun_risk", "overdue_priority"]
    blocked_start: Optional[datetime] = None   # late_train: window to avoid (default: the recommended window)
    blocked_end: Optional[datetime] = None
    department: Optional[Department] = None    # resource_unavailable
    task_id: Optional[str] = None              # resource_unavailable (one task), emergency_task, or overdue_priority
    extra_buffer_min: int = Field(15, ge=1, le=120)   # higher_overrun_risk
    overdue_hours: Optional[int] = Field(None, ge=0)  # overdue_priority
    priority: Optional[Literal["Low", "Medium", "High", "Critical"]] = None  # overdue_priority

    @field_validator("blocked_start", "blocked_end")
    @classmethod
    def _strip_tz(cls, v):
        return _naive(v)

    @model_validator(mode="after")
    def _check(self):
        if (self.blocked_start is None) != (self.blocked_end is None):
            raise ValueError("give both blocked_start and blocked_end, or neither")
        if self.blocked_start and self.blocked_end <= self.blocked_start:
            raise ValueError("blocked_end must be after blocked_start")
        if self.trigger == "resource_unavailable" and not (self.department or self.task_id):
            raise ValueError("resource_unavailable needs a department or a task_id")
        if self.trigger == "emergency_task" and not self.task_id:
            raise ValueError("emergency_task needs a task_id")
        if self.trigger == "overdue_priority" and not self.task_id:
            raise ValueError("overdue_priority needs a task_id")
        return self


class PlanTask(BaseModel):
    sequence: int
    task_id: str
    department: str
    defect_type: Optional[str] = None
    severity: Optional[str] = None
    risk_score: Optional[float] = None
    overdue_hours: Optional[int] = None
    est_duration_min: int
    duration_range_min: List[int]
    value: float


class PlanOption(BaseModel):
    label: Literal["A", "B", "C"]
    start: datetime
    end: datetime
    block_minutes: int
    work_minutes: int
    buffer_minutes: int
    block_type: str
    impact: Literal["Low", "Medium", "High"]
    impact_index: float
    expected_trains: float
    overrun_risk_pct: float
    confidence_pct: float
    resource_readiness_pct: float
    maintenance_value: float
    value_per_block_min: float
    score: float
    tasks: List[PlanTask]
    reasons: List[str]


class DeferredTask(BaseModel):
    task_id: str
    department: str
    severity: Optional[str] = None
    reason: str


class PlanOut(BaseModel):
    plan_id: str
    section_id: str
    planning_horizon: str
    departments: List[str]
    start_date: datetime
    end_date: datetime
    objective: str
    status: Literal["Generated", "Superseded"]
    recommended: str
    plans: List[PlanOption]
    explanation: str
    warnings: List[str] = []
    deferred_tasks: List[DeferredTask] = []
    summary: Dict[str, Any] = {}
    method: str
    constraints: Dict[str, Any] = {}
    created_at: datetime
    created_by: Optional[str] = None
    replanned_from: Optional[str] = None
    trigger: Optional[str] = None
    changes: List[str] = []
