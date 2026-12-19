"""
Section health map.

risk_index (0-100, higher = worse) is computed from the section's OPEN maintenance-required tasks:

    risk_index = 0.5 * average risk score
               + 0.3 * % of open tasks that are Critical
               + 0.2 * % of open tasks that are overdue

A section with no open tasks has risk_index 0.
Block overrun rate and resource readiness are reported next to it for context,
but are not part of the score.

Status thresholds are prototype settings tuned for the simulated dataset:
    >= 75 Critical | >= 65 At Risk | >= 55 Watch | otherwise Healthy
"""
from datetime import datetime, timezone
from typing import Optional

W_AVG_RISK, W_CRITICAL_PCT, W_OVERDUE_PCT = 0.5, 0.3, 0.2
THRESHOLDS = [(75, "Critical"), (65, "At Risk"), (55, "Watch")]
CLOSED = ["Completed", "Cancelled"]

METHOD = (
    "risk_index = 0.5*avg open-task risk + 0.3*%critical + 0.2*%overdue "
    "(open maintenance-required tasks only). "
    "Status: >=75 Critical, >=65 At Risk, >=55 Watch, else Healthy. "
    "Computed from simulated prototype data."
)


def status_for(risk_index: float) -> str:
    for limit, label in THRESHOLDS:
        if risk_index >= limit:
            return label
    return "Healthy"


def _pct(part: int, whole: int) -> Optional[float]:
    return round(100 * part / whole, 1) if whole else None


async def get_health_map(
    db,
    division: Optional[str] = None,
    department: Optional[str] = None,
    status: Optional[str] = None,
):
    section_query = {"division": division} if division else {}
    sections = await db.sections.find(section_query, {"_id": 0}).to_list(length=None)
    ids = [s["section_id"] for s in sections]

    task_match = {
        "section_id": {"$in": ids},
        "labels.maintenance_required": True,
        "task_status": {"$nin": CLOSED},
    }
    if department:
        task_match["department"] = department

    task_rows = await db.maintenance_tasks.aggregate([
        {"$match": task_match},
        {"$group": {
            "_id": "$section_id",
            "open_tasks": {"$sum": 1},
            "avg_risk": {"$avg": "$labels.risk_score"},
            "critical_open": {"$sum": {"$cond": [{"$eq": ["$labels.severity", "Critical"]}, 1, 0]}},
            "overdue_open": {"$sum": {"$cond": [{"$eq": ["$schedule.is_overdue", True]}, 1, 0]}},
        }},
    ]).to_list(length=None)
    tasks = {r["_id"]: r for r in task_rows}

    block_rows = await db.block_history.aggregate([
        {"$match": {"section_id": {"$in": ids}}},
        {"$group": {
            "_id": "$section_id",
            "total": {"$sum": 1},
            "overruns": {"$sum": {"$cond": [{"$eq": ["$overrun_flag", True]}, 1, 0]}},
        }},
    ]).to_list(length=None)
    blocks = {r["_id"]: r for r in block_rows}

    res_match = {"section_id": {"$in": ids}}
    if department:
        res_match["department"] = department
    resource_rows = await db.resources.aggregate([
        {"$match": res_match},
        {"$group": {
            "_id": "$section_id",
            "total": {"$sum": 1},
            "available": {"$sum": {"$cond": [{"$eq": ["$status", "Available"]}, 1, 0]}},
        }},
    ]).to_list(length=None)
    resources = {r["_id"]: r for r in resource_rows}

    out = []
    for s in sections:
        sid = s["section_id"]
        t = tasks.get(sid)
        n = t["open_tasks"] if t else 0
        avg_risk = round(t["avg_risk"], 1) if t and t["avg_risk"] is not None else None
        crit = t["critical_open"] if t else 0
        overdue = t["overdue_open"] if t else 0

        if n and avg_risk is not None:
            risk_index = round(
                W_AVG_RISK * avg_risk
                + W_CRITICAL_PCT * (100 * crit / n)
                + W_OVERDUE_PCT * (100 * overdue / n),
                1,
            )
        else:
            risk_index = 0.0

        b = blocks.get(sid)
        r = resources.get(sid)
        out.append({
            **{k: s.get(k) for k in (
                "section_id", "dataset", "division", "district_corridor", "origin_station",
                "destination_station", "origin_geo", "destination_geo", "line_type",
                "length_km", "traffic_density", "asset_age_index")},
            "open_tasks": n,
            "critical_open": crit,
            "overdue_open": overdue,
            "avg_open_risk": avg_risk,
            "block_overrun_rate_pct": _pct(b["overruns"], b["total"]) if b else None,
            "resource_readiness_pct": _pct(r["available"], r["total"]) if r else None,
            "risk_index": risk_index,
            "status": status_for(risk_index),
        })

    summary = {"Healthy": 0, "Watch": 0, "At Risk": 0, "Critical": 0}
    for row in out:
        summary[row["status"]] += 1

    if status:
        out = [row for row in out if row["status"] == status]
    out.sort(key=lambda row: row["risk_index"], reverse=True)

    return {
        "generated_at": datetime.now(timezone.utc).replace(tzinfo=None),
        "method": METHOD,
        "summary": summary,
        "sections": out,
    }
