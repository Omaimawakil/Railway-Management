"""
Persistent alerts.

Alerts live in the `alerts` collection so they can be acknowledged and resolved.
`refresh_alerts` builds them from current data and is safe to run repeatedly:
each alert has a fixed alert_id, so nothing is ever duplicated.

Rules (change the constants below to tune them):
  * Critical Overdue Task - an open, maintenance-required task that is Critical AND overdue
  * Block Overrun         - a past block that overran its plan by at least BLOCK_OVERRUN_ALERT_MIN minutes
"""
from datetime import datetime, timezone
from typing import Optional

from pymongo.errors import BulkWriteError

from app.exceptions import ConflictError, NotFoundError

BLOCK_OVERRUN_ALERT_MIN = 45
CLOSED_TASK_STATUSES = ["Completed", "Cancelled"]
ACTIVE_STATUSES = ["Open", "Acknowledged"]
SEVERITY_RANK = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
_BATCH = 1000


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


async def _insert_new(db, docs: list) -> int:
    """Insert only alerts whose alert_id does not exist yet. Returns how many were inserted."""
    existing = {a["alert_id"] async for a in db.alerts.find({}, {"_id": 0, "alert_id": 1})}
    fresh = [d for d in docs if d["alert_id"] not in existing]
    created = 0
    for i in range(0, len(fresh), _BATCH):
        try:
            result = await db.alerts.insert_many(fresh[i:i + _BATCH], ordered=False)
            created += len(result.inserted_ids)
        except BulkWriteError as e:  # another refresh inserted some of them first
            created += e.details.get("nInserted", 0)
    return created


async def refresh_alerts(db) -> dict:
    now = _now()
    docs = []

    task_query = {
        "labels.maintenance_required": True,
        "labels.severity": "Critical",
        "schedule.is_overdue": True,
        "task_status": {"$nin": CLOSED_TASK_STATUSES},
    }
    async for t in db.maintenance_tasks.find(task_query, {"_id": 0}):
        alert_id = f"ALT-TASK-{t['task_id']}"
        hours = (t.get("schedule") or {}).get("overdue_hours")
        defect = (t.get("asset") or {}).get("defect_type") or "defect"
        docs.append({
            "alert_id": alert_id,
            "alert_type": "Critical Overdue Task",
            "section_id": t["section_id"],
            "reference_id": t["task_id"],
            "severity": "Critical",
            "severity_rank": SEVERITY_RANK["Critical"],
            "risk_score": (t.get("labels") or {}).get("risk_score"),
            "message": f"Critical {defect} task {t['task_id']} in section {t['section_id']} "
                       f"is overdue by {hours} h",
            "status": "Open",
            "departments": [t["department"]] if t.get("department") else [],
            "created_at": now,
        })

    block_query = {"overrun_flag": True, "overrun_min": {"$gte": BLOCK_OVERRUN_ALERT_MIN}}
    async for b in db.block_history.find(block_query, {"_id": 0}):
        alert_id = f"ALT-BLOCK-{b['block_id']}"
        docs.append({
            "alert_id": alert_id,
            "alert_type": "Block Overrun",
            "section_id": b["section_id"],
            "reference_id": b["block_id"],
            "severity": None,
            "severity_rank": 0,
            "risk_score": None,
            "message": f"Block {b['block_id']} in section {b['section_id']} "
                       f"overran by {b['overrun_min']} min",
            "status": "Open",
            "departments": b.get("departments") or [],
            "created_at": now,
        })

    created = await _insert_new(db, docs)
    active_total = await db.alerts.count_documents({"status": {"$in": ACTIVE_STATUSES}})
    return {"created": created, "active_total": active_total}


async def list_alerts(
    db,
    section_id: Optional[str] = None,
    status: Optional[str] = None,
    alert_type: Optional[str] = None,
    severity: Optional[str] = None,
    department: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
):
    """Most important first: severity, then risk score, then newest. Resolved alerts are
    hidden unless status=Resolved is asked for."""
    query = {"status": status} if status else {"status": {"$in": ACTIVE_STATUSES}}
    if section_id:
        query["section_id"] = section_id
    if alert_type:
        query["alert_type"] = alert_type
    if severity:
        query["severity"] = severity
    if department:
        query["departments"] = department

    cursor = (
        db.alerts.find(query, {"_id": 0, "severity_rank": 0})
        .sort([("severity_rank", -1), ("risk_score", -1), ("created_at", -1), ("alert_id", 1)])
        .skip(skip)
        .limit(limit)
    )
    return await cursor.to_list(length=limit)


async def get_alert(db, alert_id: str):
    return await db.alerts.find_one({"alert_id": alert_id}, {"_id": 0, "severity_rank": 0})


async def acknowledge_alert(db, alert_id: str, user_id: str):
    alert = await get_alert(db, alert_id)
    if not alert:
        raise NotFoundError("Alert", alert_id)
    if alert["status"] == "Resolved":
        raise ConflictError("Alert is already resolved")
    if alert["status"] == "Acknowledged":
        return alert  # acknowledging twice is harmless

    await db.alerts.update_one(
        {"alert_id": alert_id, "status": "Open"},
        {"$set": {"status": "Acknowledged", "acknowledged_by": user_id, "acknowledged_at": _now()}},
    )
    return await get_alert(db, alert_id)


async def resolve_for_reference(db, reference_id: str) -> int:
    """Called when a task is Completed/Cancelled so its alert stops showing as active."""
    result = await db.alerts.update_many(
        {"reference_id": reference_id, "status": {"$in": ACTIVE_STATUSES}},
        {"$set": {"status": "Resolved", "resolved_at": _now()}},
    )
    return result.modified_count
