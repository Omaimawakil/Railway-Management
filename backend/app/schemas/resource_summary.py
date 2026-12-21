from pydantic import BaseModel


class QuantityReadiness(BaseModel):
    total: int
    available: int
    readiness_pct: float | None


class ResourceShortage(QuantityReadiness):
    section_id: str | None
    section_label: str
    resource_type: str
    reason: str


class ResourceSummary(BaseModel):
    overall: QuantityReadiness
    by_type: dict[str, QuantityReadiness]
    by_status: dict[str, int]
    unassigned_records: int
    shortages: list[ResourceShortage]
    shortage_threshold_pct: float
