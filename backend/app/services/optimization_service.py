"""
Module 3 side of planning: load data from MongoDB, build ONE clean input object, call the planner,
save the result in `optimized_plans`.

The planner itself (rule_planner.py) is a stand-in for Module 2. When the ML models and CP-SAT
optimizer are ready, replace the call to `optimize_blocks` below; the API and database stay the same.
"""
import logging
import os
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import List, Optional

from pymongo import ReturnDocument

from app.exceptions import BadRequestError, ConflictError, NotFoundError
from app.services import rule_planner
from app.services.data_service import _shortages
from app.services.rule_planner import PlanningError

logger = logging.getLogger(__name__)

CLOSED = ["Completed", "Cancelled"]
HISTORY_TTL_SECONDS = 600
_history_cache: dict = {"at": 0.0, "data": None}


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def clear_history_cache() -> None:
    _history_cache.update(at=0.0, data=None)


# ---------------------------------------------------------------- history (cached)
def _group_stats(values: list) -> tuple:
    n = len(values)
    avg = sum(values) / n
    var = sum((v - avg) ** 2 for v in values) / n
    return (avg, var ** 0.5, n)


async def _load_history(db) -> dict:
    """Facts learned from past data. The same for every request, so it is cached for a few minutes."""
    if _history_cache["data"] and time.time() - _history_cache["at"] < HISTORY_TTL_SECONDS:
        return _history_cache["data"]

    # repair durations
    by_defect, by_dept_sev, overall = defaultdict(list), defaultdict(list), []
    cursor = db.maintenance_tasks.find({}, {"_id": 0, "department": 1, "asset.defect_type": 1,
                                            "labels.severity": 1, "labels.actual_repair_min": 1})
    async for t in cursor:
        minutes = (t.get("labels") or {}).get("actual_repair_min")
        if minutes is None:
            continue
        dept, sev = t.get("department"), (t.get("labels") or {}).get("severity")
        by_defect[(dept, (t.get("asset") or {}).get("defect_type"), sev)].append(minutes)
        by_dept_sev[(dept, sev)].append(minutes)
        overall.append(minutes)
    duration_table = {
        "by_defect": {k: _group_stats(v) for k, v in by_defect.items()},
        "by_dept_severity": {k: _group_stats(v) for k, v in by_dept_sev.items()},
        "overall": _group_stats(overall) if overall else (105.0, 40.0, 0),
    }

    # block overruns
    bucket, section, minutes_list = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), []
    total = over = 0
    async for b in db.block_history.find({}, {"_id": 0, "section_id": 1, "resource_readiness_pct": 1,
                                              "overrun_flag": 1, "overrun_min": 1}):
        flag = bool(b.get("overrun_flag"))
        total += 1
        over += flag
        if b.get("resource_readiness_pct") is not None:
            k = rule_planner._readiness_bucket(b["resource_readiness_pct"])
            bucket[k][0] += flag
            bucket[k][1] += 1
        section[b["section_id"]][0] += flag
        section[b["section_id"]][1] += 1
        if flag and b.get("overrun_min"):
            minutes_list.append(b["overrun_min"])
    network_rate = over / total if total else 0.5
    overrun_stats = {
        "network_rate": network_rate,
        "bucket_rates": {k: v[0] / v[1] for k, v in bucket.items() if v[1] >= 20},
        "section_rates": {k: (v[0] / v[1], v[1]) for k, v in section.items()},
    }

    # network traffic pattern
    network_rows = [
        {"hour": r["_id"]["hour"], "category": r["_id"]["category"], "priority": r["_id"]["priority"], "count": r["n"]}
        async for r in db.train_movements.aggregate([
            {"$group": {"_id": {"hour": "$hour", "category": "$train_category", "priority": "$priority"},
                        "n": {"$sum": 1}}}])
    ]
    span = await db.train_movements.aggregate([
        {"$group": {"_id": None, "first": {"$min": "$scheduled_entry"}, "last": {"$max": "$scheduled_entry"}}}
    ]).to_list(length=1)
    n_days = max(1, (span[0]["last"] - span[0]["first"]).days + 1) if span else 365
    n_sections = max(1, await db.sections.count_documents({}))

    data = {
        "duration_table": duration_table,
        "overrun_stats": overrun_stats,
        "overrun_minutes": sorted(minutes_list),
        "network_rows": network_rows,
        "n_days": n_days,
        "n_sections": n_sections,
    }
    _history_cache.update(at=time.time(), data=data)
    return data


async def _section_profile(db, section_id: str, history: dict) -> dict:
    rows = [
        {"hour": r["_id"]["hour"], "category": r["_id"]["category"], "priority": r["_id"]["priority"], "count": r["n"]}
        async for r in db.train_movements.aggregate([
            {"$match": {"section_id": section_id}},
            {"$group": {"_id": {"hour": "$hour", "category": "$train_category", "priority": "$priority"},
                        "n": {"$sum": 1}}}])
    ]
    return rule_planner.build_profile(rows, history["network_rows"], history["n_days"], history["n_sections"])


# ---------------------------------------------------------------- plan ids
async def _next_plan_id(db) -> str:
    year = _now().year
    doc = await db.counters.find_one_and_update(
        {"_id": f"plan-{year}"}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    return f"PLAN-{year}-{doc['seq']:03d}"


# ---------------------------------------------------------------- generate
def _run_planner(payload: dict) -> dict:
    """Dispatch to Module 2 (ML + CP-SAT) or the rule planner based on PLANNER_ENGINE."""
    engine = os.getenv("PLANNER_ENGINE", "rule").strip().lower()
    if engine == "ml":
        try:
            from module2.optimizer.planner import optimize_blocks as ml_optimize
            return ml_optimize(payload)
        except PlanningError:
            raise
        except Exception as exc:
            logger.warning("Module 2 ML planner failed (%s); falling back to rule-based planner", exc)
            res = rule_planner.optimize_blocks(payload)
            msg = (
                "ML models not found; fell back to rule-based planner."
                if "not found" in str(exc).lower()
                else "ML planner unavailable; fell back to rule-based planner."
            )
            res.setdefault("warnings", []).append(msg)
            return res
    return rule_planner.optimize_blocks(payload)


async def _build_plan(db, request: dict, constraints: dict) -> dict:
    section = await db.sections.find_one({"section_id": request["section_id"]}, {"_id": 0})
    if not section:
        raise NotFoundError("Section", request["section_id"])

    departments = list(request["departments"])
    forced_ids = list(dict.fromkeys(constraints.get("forced_task_ids") or []))
    for forced_id in forced_ids:
        forced = await db.maintenance_tasks.find_one({"task_id": forced_id}, {"_id": 0, "department": 1, "section_id": 1,
                                                                              "task_status": 1})
        if not forced:
            raise NotFoundError("Task", forced_id)
        if forced["section_id"] != request["section_id"]:
            raise BadRequestError(f"Task {forced_id} belongs to section {forced['section_id']}, not {request['section_id']}")
        if forced.get("task_status") in CLOSED:
            raise ConflictError(f"Task {forced_id} is already {forced['task_status']}")
        if forced["department"] not in departments:
            departments.append(forced["department"])

    tasks = await db.maintenance_tasks.find({
        "section_id": request["section_id"],
        "department": {"$in": departments},
        "labels.maintenance_required": True,
        "task_status": {"$nin": CLOSED},
    }, {"_id": 0}).to_list(length=None)

    overrides = constraints.get("priority_overrides") or {}
    if overrides:
        for t in tasks:
            ov = overrides.get(t.get("task_id"))
            if not ov:
                continue
            sched = dict(t.get("schedule") or {})
            cur_overdue = float(sched.get("overdue_hours") or 0)
            sched["overdue_hours"] = max(cur_overdue, float(ov.get("overdue_hours") or 720))
            sched["is_overdue"] = True
            t["schedule"] = sched
            if ov.get("severity"):
                lbl = dict(t.get("labels") or {})
                lbl["severity"] = ov["severity"]
                t["labels"] = lbl

    history = await _load_history(db)
    profile = await _section_profile(db, request["section_id"], history)

    warnings: List[str] = []
    supervisors = {r["_id"] async for r in db.resources.aggregate([
        {"$match": {"section_id": request["section_id"], "status": "Available", "is_usable": True,
                    "resource_type": "Supervisor"}},
        {"$group": {"_id": "$department"}}])}

    rules = await db.compatibility_rules.find({"dataset": section.get("dataset")}, {"_id": 0}).to_list(length=None)
    if not rules:
        warnings.append("No compatibility rules found for this dataset; only same-department tasks will be bundled.")

    payload = {
        "section": section,
        "start": request["start_date"],
        "end": request["end_date"],
        "tasks": tasks,
        "rules": rules,
        "duration_table": history["duration_table"],
        "overrun_stats": history["overrun_stats"],
        "overrun_minutes": history["overrun_minutes"],
        "profile": profile,
        "constraints": constraints,
        "warnings": warnings,
        "departments_with_supervisor": supervisors,
        "shortages_fn": _shortages,
    }
    try:
        return _run_planner(payload)
    except PlanningError as e:
        raise ConflictError(e.message, e.details)


async def optimize(db, request: dict, user_id: str, constraints: Optional[dict] = None, replanned_from: str = None,
                   trigger: str = None) -> dict:
    constraints = constraints or {}
    result = await _build_plan(db, request, constraints)
    plan_id = await _next_plan_id(db)
    doc = {
        "plan_id": plan_id,
        "section_id": request["section_id"],
        "planning_horizon": request["planning_horizon"],
        "departments": request["departments"],
        "start_date": request["start_date"],
        "end_date": request["end_date"],
        "objective": request["objective"],
        "status": "Generated",
        **result,
        "constraints": constraints,
        "created_at": _now(),
        "created_by": user_id,
        "replanned_from": replanned_from,
        "trigger": trigger,
        "changes": [],
    }
    await db.optimized_plans.insert_one(dict(doc))
    logger.info("Plan %s generated for %s by %s (A: %s, %d task(s))", plan_id, request["section_id"], user_id,
                result["plans"][0]["start"], len(result["plans"][0]["tasks"]))
    return doc


# ---------------------------------------------------------------- read
async def get_plan(db, plan_id: str) -> dict:
    plan = await db.optimized_plans.find_one({"plan_id": plan_id}, {"_id": 0})
    if not plan:
        raise NotFoundError("Plan", plan_id)
    return plan


async def list_plans(db, section_id: Optional[str] = None, status: Optional[str] = None, skip: int = 0, limit: int = 20):
    query = {}
    if section_id:
        query["section_id"] = section_id
    if status:
        query["status"] = status
    cursor = db.optimized_plans.find(query, {"_id": 0}).sort([("created_at", -1), ("plan_id", -1)]).skip(skip).limit(limit)
    return await cursor.to_list(length=limit)


# ---------------------------------------------------------------- replan
def _fmt(dt: datetime) -> str:
    return dt.strftime("%a %d %b %H:%M")


def _format_not_scheduled_reason(task_id: str, new: dict, task_doc: Optional[dict]) -> str:
    deferred = next((d for d in (new.get("deferred_tasks") or []) if d.get("task_id") == task_id), None)
    if task_doc:
        r = task_doc.get("readiness") or {}
        req_crew = r.get("required_crew")
        avail_crew = r.get("crew_available")
        if (r.get("crew_gap") or 0) > 0 and req_crew is not None and avail_crew is not None:
            dept = task_doc.get("department") or ""
            return f"crew short (needs {req_crew} {dept} crew, {avail_crew} available)"
        if r.get("material_available") is False:
            return "material unavailable"
        if r.get("machine_available") is False:
            return "machine unavailable"
    if deferred and deferred.get("reason"):
        reason = deferred["reason"]
        if reason.startswith("not ready: "):
            return reason[len("not ready: "):]
        return reason
    return "no compatible window / dependency not met"


def _build_replan_changes(old: dict, new: dict, trigger: str, req: dict, task_doc: Optional[dict]) -> List[str]:
    old_a = next(p for p in old["plans"] if p["label"] == old["recommended"])
    new_a = new["plans"][0]
    old_ids = [t["task_id"] for t in old_a["tasks"]]
    new_ids = [t["task_id"] for t in new_a["tasks"]]
    win_str = f"{new_a['start'].strftime('%H:%M')}-{new_a['end'].strftime('%H:%M')}"
    window_moved = (old_a["start"], old_a["end"]) != (new_a["start"], new_a["end"])

    changes: List[str] = []
    if window_moved:
        changes.append(
            f"Plan A moved from {_fmt(old_a['start'])}-{old_a['end'].strftime('%H:%M')} "
            f"to {_fmt(new_a['start'])}-{new_a['end'].strftime('%H:%M')}"
        )

    target_id = req.get("task_id")
    handled_ids = set()
    if trigger in ("emergency_task", "overdue_priority") and target_id:
        handled_ids.add(target_id)
        if target_id in new_ids:
            if target_id not in old_ids:
                changes.append(f"{target_id} moved into Plan A ({win_str})")
            else:
                changes.append(f"{target_id} stayed in Plan A ({win_str})")
        else:
            why = _format_not_scheduled_reason(target_id, new, task_doc)
            changes.append(f"{target_id} not scheduled: {why}")
    elif trigger == "resource_unavailable":
        if target_id:
            handled_ids.add(target_id)
            if target_id in old_ids and target_id not in new_ids:
                changes.append(f"{target_id} removed from Plan A (resource unavailable)")
            else:
                changes.append(f"{target_id} excluded (resource unavailable)")
        if req.get("department"):
            changes.append(f"{req['department']} department excluded (resource unavailable)")

    added = [i for i in new_ids if i not in old_ids and i not in handled_ids]
    removed = [i for i in old_ids if i not in new_ids and i not in handled_ids]
    if added:
        changes.append("Tasks added to Plan A: " + ", ".join(added))
    if removed:
        changes.append("Tasks removed from Plan A: " + ", ".join(removed))

    if new_a["buffer_minutes"] != old_a["buffer_minutes"]:
        changes.append(f"Buffer changed from {old_a['buffer_minutes']} to {new_a['buffer_minutes']} min")

    if not changes:
        changes.append("Plan A window is unchanged")
    return changes


async def replan(db, req: dict, user_id: str) -> dict:
    old = await get_plan(db, req["plan_id"])
    if old["status"] == "Superseded":
        raise ConflictError(f"Plan {old['plan_id']} was already replanned; replan from the newest plan for this section")

    cons = {k: list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v
            for k, v in (old.get("constraints") or {}).items()}
    cons.setdefault("blocked_windows", [])
    cons.setdefault("excluded_task_ids", [])
    cons.setdefault("excluded_departments", [])
    cons.setdefault("forced_task_ids", [])
    cons["forced_task_ids"] = list(dict.fromkeys(cons["forced_task_ids"]))
    trigger = req["trigger"]

    task_doc = None
    if req.get("task_id"):
        task_doc = await db.maintenance_tasks.find_one(
            {"task_id": req["task_id"]},
            {"_id": 0, "task_id": 1, "section_id": 1, "department": 1, "task_status": 1, "readiness": 1},
        )
        if not task_doc:
            raise NotFoundError("Task", req["task_id"])
        if trigger == "overdue_priority":
            if task_doc["section_id"] != old["section_id"]:
                raise BadRequestError(
                    f"Task {req['task_id']} belongs to section {task_doc['section_id']}, not {old['section_id']}"
                )
            if task_doc.get("task_status") in CLOSED:
                raise ConflictError(f"Task {req['task_id']} is already {task_doc['task_status']}")

    if trigger == "late_train":
        if req.get("blocked_start"):
            window = {"start": req["blocked_start"], "end": req["blocked_end"]}
        else:
            a = next(p for p in old["plans"] if p["label"] == old["recommended"])
            window = {"start": a["start"], "end": a["end"]}
        cons["blocked_windows"].append(window)
    elif trigger == "resource_unavailable":
        if req.get("task_id") and req["task_id"] not in cons["excluded_task_ids"]:
            cons["excluded_task_ids"].append(req["task_id"])
        if req.get("department") and req["department"] not in cons["excluded_departments"]:
            cons["excluded_departments"].append(req["department"])
    elif trigger == "emergency_task":
        if req["task_id"] not in cons["forced_task_ids"]:
            cons["forced_task_ids"].append(req["task_id"])
    elif trigger == "higher_overrun_risk":
        cons["extra_buffer_min"] = int(cons.get("extra_buffer_min") or 0) + req["extra_buffer_min"]
    elif trigger == "overdue_priority":
        overrides = dict(cons.get("priority_overrides") or {})
        overrides[req["task_id"]] = {
            "overdue_hours": req["overdue_hours"] if req.get("overdue_hours") is not None else 720,
            "severity": req.get("priority"),
        }
        cons["priority_overrides"] = overrides

    request = {k: old[k] for k in ("section_id", "planning_horizon", "departments", "start_date", "end_date", "objective")}
    new = await optimize(db, request, user_id, constraints=cons, replanned_from=old["plan_id"], trigger=trigger)

    changes = _build_replan_changes(old, new, trigger, req, task_doc)
    new["changes"] = changes
    await db.optimized_plans.update_one({"plan_id": new["plan_id"]}, {"$set": {"changes": changes}})
    await db.optimized_plans.update_one({"plan_id": old["plan_id"]}, {"$set": {"status": "Superseded"}})
    logger.info("Plan %s replanned as %s (trigger=%s) by %s", old["plan_id"], new["plan_id"], trigger, user_id)
    return new
