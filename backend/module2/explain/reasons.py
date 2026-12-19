"""
Stage F: structured reason codes and human-readable change summaries.

Gives every optimised or replanned block stable machine-readable reason codes
that the backend and frontend can display alongside plain-English explanations.
"""
from datetime import datetime
from typing import Dict, List, Optional

REASON_CATALOG: Dict[str, str] = {
    "LOW_TRAFFIC_IMPACT": "Scheduled in a low train-traffic window",
    "MEDIUM_TRAFFIC_IMPACT": "Scheduled in a moderate train-traffic window",
    "HIGH_TRAFFIC_IMPACT": "Scheduled in a high train-traffic window (no lower-impact slot available)",
    "OPPORTUNITY_WINDOW": "Aligned with an ML-detected goods-traffic opportunity window",
    "BUNDLE_INTEGRATED": "Multi-department tasks bundled into one Integrated Block",
    "BUNDLE_SINGLE_DEPT": "Single-department tasks grouped into one possession",
    "CONFIDENCE_BUFFER_APPLIED": "Overrun buffer sized from ML overrun risk and duration uncertainty",
    "REPLAN_LATE_TRAIN": "Replanned around a late-train blocked window",
    "REPLAN_RESOURCE_UNAVAILABLE": "Replanned after excluding unavailable task/department resources",
    "REPLAN_EMERGENCY_TASK": "Replanned to force an emergency task into Plan A",
    "REPLAN_OVERRUN_BUFFER": "Replanned with an increased overrun buffer",
    "REPLAN_OVERDUE_PRIORITY": "Replanned after raising a task's overdue hours / priority",
}

TRIGGER_REASON_CODE = {
    "late_train": "REPLAN_LATE_TRAIN",
    "resource_unavailable": "REPLAN_RESOURCE_UNAVAILABLE",
    "emergency_task": "REPLAN_EMERGENCY_TASK",
    "higher_overrun_risk": "REPLAN_OVERRUN_BUFFER",
    "overdue_priority": "REPLAN_OVERDUE_PRIORITY",
}


def _fmt(dt: datetime) -> str:
    return dt.strftime("%a %d %b %H:%M")


def summarize_changes(old_plan: dict, new_plan: dict) -> List[str]:
    """Compare old Plan A vs new Plan A (matches optimization_service.replan change bullets)."""
    old_plans = old_plan.get("plans") or []
    new_plans = new_plan.get("plans") or []
    if not old_plans or not new_plans:
        return []

    old_rec = old_plan.get("recommended", "A")
    old_a = next((p for p in old_plans if p.get("label") == old_rec), old_plans[0])
    new_a = new_plans[0]

    old_ids = [t["task_id"] for t in old_a.get("tasks") or []]
    new_ids = [t["task_id"] for t in new_a.get("tasks") or []]
    changes: List[str] = []

    if (old_a.get("start"), old_a.get("end")) != (new_a.get("start"), new_a.get("end")):
        changes.append(
            f"Plan A moved from {_fmt(old_a['start'])}-{old_a['end'].strftime('%H:%M')} "
            f"to {_fmt(new_a['start'])}-{new_a['end'].strftime('%H:%M')}"
        )
    else:
        changes.append("Plan A window is unchanged")

    added = [i for i in new_ids if i not in old_ids]
    removed = [i for i in old_ids if i not in new_ids]
    if added:
        changes.append("Tasks added to Plan A: " + ", ".join(added))
    if removed:
        changes.append("Tasks removed from Plan A: " + ", ".join(removed))

    if new_a.get("buffer_minutes") != old_a.get("buffer_minutes"):
        changes.append(f"Buffer changed from {old_a.get('buffer_minutes')} to {new_a.get('buffer_minutes')} min")
    return changes


def explain_plan(plan_result: dict, *, trigger: Optional[str] = None, old_plan: Optional[dict] = None) -> dict:
    """Return structured reason codes and change summary for an optimised plan result."""
    plans = plan_result.get("plans") or []
    codes: List[str] = []
    if plans:
        a = plans[0]
        impact = str(a.get("impact") or "").lower()
        if impact == "low":
            codes.append("LOW_TRAFFIC_IMPACT")
        elif impact == "medium":
            codes.append("MEDIUM_TRAFFIC_IMPACT")
        elif impact == "high":
            codes.append("HIGH_TRAFFIC_IMPACT")

        if any("opportunity window" in r.lower() for r in a.get("reasons") or []):
            codes.append("OPPORTUNITY_WINDOW")

        if a.get("block_type") == "Integrated Block":
            codes.append("BUNDLE_INTEGRATED")
        else:
            codes.append("BUNDLE_SINGLE_DEPT")

        codes.append("CONFIDENCE_BUFFER_APPLIED")

    if trigger and trigger in TRIGGER_REASON_CODE:
        codes.append(TRIGGER_REASON_CODE[trigger])

    changes = summarize_changes(old_plan, plan_result) if old_plan else []
    return {
        "reason_codes": codes,
        "reason_descriptions": {c: REASON_CATALOG.get(c, c) for c in codes},
        "changes": changes,
    }
