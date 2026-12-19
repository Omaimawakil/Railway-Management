"""
Stage F: replanning for the five operational triggers:
- late_train
- resource_unavailable
- emergency_task
- higher_overrun_risk
- overdue_priority

Mutates a fresh copy of constraints/tasks, re-runs CP-SAT + ML `optimize_blocks`,
and attaches structured reason codes and change summaries via `module2.explain`.
"""
import copy
from typing import Optional, Union

from module2.explain.reasons import explain_plan
from module2.optimizer.planner import optimize_blocks

VALID_TRIGGERS = (
    "late_train",
    "resource_unavailable",
    "emergency_task",
    "higher_overrun_risk",
    "overdue_priority",
)


def replan(
    payload: dict,
    trigger: Union[str, dict],
    *,
    old_plan: Optional[dict] = None,
) -> dict:
    """Re-optimise a maintenance plan for one of the five operational triggers.

    `trigger` may be a string (e.g. "late_train") with details in `payload.get("constraints")`
    or a dict such as {"trigger": "overdue_priority", "task_id": "T-1", "overdue_hours": 720}.
    """
    if isinstance(trigger, dict):
        trig_name = trigger.get("trigger") or trigger.get("type")
        trig_data = trigger
    else:
        trig_name = trigger
        trig_data = {}

    if trig_name not in VALID_TRIGGERS:
        raise ValueError(f"Unsupported replan trigger '{trig_name}'. Must be one of {VALID_TRIGGERS}.")

    new_payload = copy.deepcopy(payload)
    cons = dict(new_payload.get("constraints") or {})
    cons["blocked_windows"] = list(cons.get("blocked_windows") or [])
    cons["excluded_task_ids"] = list(cons.get("excluded_task_ids") or [])
    cons["excluded_departments"] = list(cons.get("excluded_departments") or [])
    cons["forced_task_ids"] = list(dict.fromkeys(cons.get("forced_task_ids") or []))

    if trig_name == "late_train":
        if trig_data.get("blocked_start") and trig_data.get("blocked_end"):
            cons["blocked_windows"].append({
                "start": trig_data["blocked_start"],
                "end": trig_data["blocked_end"],
            })
        elif old_plan and old_plan.get("plans"):
            rec = old_plan.get("recommended", "A")
            old_a = next((p for p in old_plan["plans"] if p.get("label") == rec), old_plan["plans"][0])
            cons["blocked_windows"].append({"start": old_a["start"], "end": old_a["end"]})

    elif trig_name == "resource_unavailable":
        if trig_data.get("task_id"):
            cons["excluded_task_ids"].append(trig_data["task_id"])
        if trig_data.get("department"):
            cons["excluded_departments"].append(trig_data["department"])

    elif trig_name == "emergency_task":
        if trig_data.get("task_id") and trig_data["task_id"] not in cons["forced_task_ids"]:
            cons["forced_task_ids"].append(trig_data["task_id"])

    elif trig_name == "higher_overrun_risk":
        extra = int(trig_data.get("extra_buffer_min") or 15)
        cons["extra_buffer_min"] = int(cons.get("extra_buffer_min") or 0) + extra

    elif trig_name == "overdue_priority":
        target_id = trig_data.get("task_id")
        if not target_id:
            raise ValueError("overdue_priority trigger requires 'task_id'")
        new_overdue = trig_data.get("overdue_hours")
        new_priority = trig_data.get("priority") or trig_data.get("severity")
        for t in new_payload.get("tasks") or []:
            if t.get("task_id") == target_id:
                sched = dict(t.get("schedule") or {})
                cur_overdue = float(sched.get("overdue_hours") or 0)
                if new_overdue is not None:
                    sched["overdue_hours"] = max(cur_overdue, float(new_overdue))
                else:
                    sched["overdue_hours"] = max(cur_overdue, 720.0)
                sched["is_overdue"] = True
                t["schedule"] = sched
                if new_priority:
                    lbl = dict(t.get("labels") or {})
                    lbl["severity"] = new_priority
                    t["labels"] = lbl
                break

    new_payload["constraints"] = cons
    result = optimize_blocks(new_payload)
    exp = explain_plan(result, trigger=trig_name, old_plan=old_plan)
    result["trigger"] = trig_name
    result["reason_codes"] = exp["reason_codes"]
    result["reason_descriptions"] = exp["reason_descriptions"]
    if exp["changes"]:
        result["changes"] = exp["changes"]
    return result
