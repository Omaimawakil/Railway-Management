from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel

from app.schemas.section import GeoPoint

HealthStatus = Literal["Healthy", "Watch", "At Risk", "Critical"]


class SectionHealth(BaseModel):
    section_id: str
    dataset: Optional[str] = None
    division: Optional[str] = None
    district_corridor: Optional[str] = None
    origin_station: Optional[str] = None
    destination_station: Optional[str] = None
    origin_geo: Optional[GeoPoint] = None
    destination_geo: Optional[GeoPoint] = None
    line_type: Optional[str] = None
    length_km: Optional[float] = None
    traffic_density: Optional[float] = None
    asset_age_index: Optional[float] = None

    open_tasks: int
    critical_open: int
    overdue_open: int
    avg_open_risk: Optional[float] = None
    block_overrun_rate_pct: Optional[float] = None
    resource_readiness_pct: Optional[float] = None

    risk_index: float
    status: HealthStatus


class HealthMap(BaseModel):
    generated_at: datetime
    method: str
    summary: Dict[str, int]
    sections: List[SectionHealth]
