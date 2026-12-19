"""Feature engineering shared by training AND inference (same code = no train/serve mismatch).

Inputs are plain dicts shaped like the MongoDB documents (nested: asset.*, context.*, schedule.*,
readiness.*). Missing values become NaN; the models handle NaN natively and unseen categories
are encoded as -1, so incomplete inputs never crash a prediction.
"""
import math
from typing import Any, Iterable, List, Optional

import numpy as np
import pandas as pd

TASK_NUM = {   # feature name -> path inside the task document
    "age_years": ("asset", "age_years"),
    "traffic_density": ("context", "traffic_density"),
    "previous_failures_12m": ("context", "previous_failures_12m"),
    "days_since_service": ("context", "days_since_service"),
    "rail_wear_mm": ("context", "rail_wear_mm"),
    "track_vibration": ("context", "track_vibration"),
    "overdue_hours": ("schedule", "overdue_hours"),
    "crew_available": ("readiness", "crew_available"),
    "required_crew": ("readiness", "required_crew"),
    "crew_gap": ("readiness", "crew_gap"),
    "readiness_score": ("readiness", "readiness_score"),
}
TASK_BOOL = {
    "material_ok": ("readiness", "material_available"),
    "machine_ok": ("readiness", "machine_available"),
}
TASK_CAT = {
    "department": ("department",),
    "asset_type": ("asset", "type"),
    "defect_type": ("asset", "defect_type"),
    "season": ("season",),
    "ballast_condition": ("context", "ballast_condition"),
}

# The risk model is about SAFETY criticality, so resource readiness is deliberately left out.
RISK_NUM = ["age_years", "traffic_density", "previous_failures_12m", "days_since_service",
            "rail_wear_mm", "track_vibration", "overdue_hours"]
RISK_CAT = ["department", "asset_type", "defect_type", "season", "ballast_condition"]

# Repair time depends on the work and on what is available to do it. Overdue time and the
# severity/risk labels are left out on purpose (not causes of repair time; avoids label leakage).
DURATION_NUM = ["age_years", "traffic_density", "previous_failures_12m", "days_since_service",
                "rail_wear_mm", "track_vibration", "crew_available", "required_crew", "crew_gap",
                "readiness_score", "material_ok", "machine_ok"]
DURATION_CAT = ["department", "asset_type", "defect_type", "season", "ballast_condition"]

BLOCK_NUM = ["planned_duration_min", "tasks_count", "departments_count",
             "resource_readiness_pct", "train_conflicts"]
BLOCK_CAT = ["block_type"]


def _get(doc: Optional[dict], path: tuple) -> Any:
    cur = doc
    for key in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


def _num(value: Any) -> float:
    if value is None:
        return np.nan
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    try:
        f = float(value)
    except (TypeError, ValueError):
        return np.nan
    return np.nan if math.isnan(f) else f


def task_row(task: dict) -> dict:
    """One flat feature row (all task features) from a task document."""
    row = {name: _num(_get(task, path)) for name, path in TASK_NUM.items()}
    row.update({name: _num(_get(task, path)) for name, path in TASK_BOOL.items()})
    row.update({name: (_get(task, path) if _get(task, path) is not None else "unknown")
                for name, path in TASK_CAT.items()})
    return row


def task_frame(tasks: Iterable[dict], num: List[str], cat: List[str]) -> pd.DataFrame:
    rows = [task_row(t) for t in tasks]
    return pd.DataFrame(rows, columns=list(TASK_NUM) + list(TASK_BOOL) + list(TASK_CAT))[num + cat]


def apply_resources(task: dict, resources: Optional[dict]) -> dict:
    """Return a copy of the task with a what-if resource situation applied.
    resources may contain: crew_available, material_available, machine_available."""
    if not resources:
        return task
    t = {**task, "readiness": dict(task.get("readiness") or {})}
    r = t["readiness"]
    for key in ("crew_available", "material_available", "machine_available"):
        if key in resources and resources[key] is not None:
            r[key] = resources[key]
    req = r.get("required_crew")
    if req is not None and r.get("crew_available") is not None:
        r["crew_gap"] = max(0, req - r["crew_available"])
    parts = []
    if req:
        parts.append(min(1.0, (r.get("crew_available") or 0) / req))
    if r.get("material_available") is not None:
        parts.append(1.0 if r["material_available"] else 0.0)
    if r.get("machine_available") is not None:
        parts.append(1.0 if r["machine_available"] else 0.0)
    if parts:
        r["readiness_score"] = round(sum(parts) / len(parts), 3)
    return t


def block_row(ctx: dict) -> dict:
    depts = ctx.get("departments")
    n_dept = ctx.get("departments_count")
    if n_dept is None:
        n_dept = len(depts) if isinstance(depts, (list, tuple, set)) else (1 if depts else np.nan)
    return {
        "planned_duration_min": _num(ctx.get("planned_duration_min")),
        "tasks_count": _num(ctx.get("tasks_count")),
        "departments_count": _num(n_dept),
        "resource_readiness_pct": _num(ctx.get("resource_readiness_pct")),
        "train_conflicts": _num(ctx.get("train_conflicts")),
        "block_type": ctx.get("block_type") or "unknown",
    }


def block_frame(blocks: Iterable[dict]) -> pd.DataFrame:
    return pd.DataFrame([block_row(b) for b in blocks], columns=BLOCK_NUM + BLOCK_CAT)
