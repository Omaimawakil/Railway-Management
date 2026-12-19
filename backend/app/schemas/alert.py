from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel

AlertStatus = Literal["Open", "Acknowledged", "Resolved"]


class Alert(BaseModel):
    alert_id: str
    alert_type: str          # "Critical Overdue Task" | "Block Overrun"
    section_id: str
    reference_id: str        # task_id or block_id, whichever triggered it
    severity: Optional[str] = None
    risk_score: Optional[float] = None
    message: str
    status: AlertStatus = "Open"
    departments: List[str] = []
    created_at: Optional[datetime] = None
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None


class AlertRefreshResult(BaseModel):
    created: int
    active_total: int
