"""Tests for Stage F: replan(payload, trigger) across all 5 triggers and reason codes."""
from datetime import datetime, timedelta
import pytest

from module2.explain import explain_plan
from module2.optimizer import optimize_blocks
from module2.replanning import replan

T0 = datetime(2026, 3, 10, 6, 0)


def _task(tid, dept="Engineering", defect="Track Geometry", severity="High", risk_score=75, overdue_hours=120):
    return {
        "task_id": tid,
        "section_id": "SEC-001",
        "department": dept,
        "season": "Winter",
        "asset": {"type": defect, "defect_type": defect, "age_years": 10},
        "context": {
            "traffic_density": 65,
            "previous_failures_12m": 2,
            "days_since_service": 60,
            "rail_wear_mm": 4.0,
            "track_vibration": 1.1,
            "ballast_condition": "Fair",
        },
        "schedule": {"is_overdue": overdue_hours > 0, "overdue_hours": overdue_hours},
        "readiness": {
            "crew_available": 4,
            "required_crew": 4,
            "crew_gap": 0,
            "material_available": True,
            "machine_available": True,
            "readiness_score": 1.0,
        },
        "labels": {"severity": severity, "risk_score": risk_score},
    }


def _base_payload():
    return {
        "section": {"section_id": "SEC-001", "traffic_density": 65},
        "start": T0,
        "end": T0 + timedelta(hours=18),
        "tasks": [
            _task("E-1", "Engineering", "Track Geometry", severity="Critical", risk_score=90, overdue_hours=300),
            _task("E-2", "Engineering", "Ballast Deficiency", severity="Medium", risk_score=55, overdue_hours=80),
            _task("E-EMG", "Engineering", "Turnout Defect", severity="Low", risk_score=30, overdue_hours=20),
        ],
        "rules": [],
        "constraints": {},
        "departments_with_supervisor": {"Engineering"},
    }


def test_replan_late_train_moves_window():
    payload = _base_payload()
    old_plan = optimize_blocks(payload)
    old_a = old_plan["plans"][0]

    new_plan = replan(payload, "late_train", old_plan=old_plan)
    new_a = new_plan["plans"][0]
    assert (new_a["start"], new_a["end"]) != (old_a["start"], old_a["end"])
    assert "REPLAN_LATE_TRAIN" in new_plan["reason_codes"]
    assert any("Plan A moved" in c for c in new_plan["changes"])


def test_replan_resource_unavailable_excludes_task():
    payload = _base_payload()
    old_plan = optimize_blocks(payload)
    new_plan = replan(payload, {"trigger": "resource_unavailable", "task_id": "E-1"}, old_plan=old_plan)
    plan_a_ids = {t["task_id"] for t in new_plan["plans"][0]["tasks"]}
    assert "E-1" not in plan_a_ids
    assert any(d["task_id"] == "E-1" for d in new_plan["deferred_tasks"])
    assert "REPLAN_RESOURCE_UNAVAILABLE" in new_plan["reason_codes"]


def test_replan_emergency_task_forces_task_into_plan_a():
    payload = _base_payload()
    new_plan = replan(payload, {"trigger": "emergency_task", "task_id": "E-EMG"})
    plan_a_ids = {t["task_id"] for t in new_plan["plans"][0]["tasks"]}
    assert "E-EMG" in plan_a_ids
    assert "REPLAN_EMERGENCY_TASK" in new_plan["reason_codes"]

    # Second emergency task accumulates and dedupes in forced_task_ids
    payload2 = {**payload, "constraints": {"forced_task_ids": ["E-EMG"]}}
    new_plan2 = replan(payload2, {"trigger": "emergency_task", "task_id": "E-2"}, old_plan=new_plan)
    plan_a_ids2 = {t["task_id"] for t in new_plan2["plans"][0]["tasks"]}
    assert "E-EMG" in plan_a_ids2 and "E-2" in plan_a_ids2


def test_replan_higher_overrun_risk_increases_buffer():
    payload = _base_payload()
    old_plan = optimize_blocks(payload)
    old_buf = old_plan["plans"][0]["buffer_minutes"]

    new_plan = replan(payload, {"trigger": "higher_overrun_risk", "extra_buffer_min": 20}, old_plan=old_plan)
    new_buf = new_plan["plans"][0]["buffer_minutes"]
    assert new_buf > old_buf
    assert "REPLAN_OVERRUN_BUFFER" in new_plan["reason_codes"]


def test_replan_overdue_priority_brings_newly_urgent_task_into_plan():
    payload = {
        "section": {"section_id": "SEC-001", "traffic_density": 65},
        "start": T0,
        "end": T0 + timedelta(hours=18),
        "tasks": [
            _task("E-1", "Engineering", "Track Geometry", severity="High", risk_score=80, overdue_hours=200),
            _task("E-2", "Engineering", "Ballast Deficiency", severity="High", risk_score=78, overdue_hours=180),
            _task("E-3", "Engineering", "Track Geometry", severity="High", risk_score=76, overdue_hours=160),
            _task("E-4", "Engineering", "Ballast Deficiency", severity="High", risk_score=74, overdue_hours=140),
            _task("E-URG", "Engineering", "Turnout Defect", severity="Low", risk_score=30, overdue_hours=5),
        ],
        "rules": [],
        "constraints": {},
        "departments_with_supervisor": {"Engineering"},
    }
    old_plan = optimize_blocks(payload)
    old_ids = {t["task_id"] for t in old_plan["plans"][0]["tasks"]}
    assert "E-URG" not in old_ids

    new_plan = replan(
        payload,
        {"trigger": "overdue_priority", "task_id": "E-URG", "overdue_hours": 720, "priority": "Critical"},
        old_plan=old_plan,
    )
    new_ids = {t["task_id"] for t in new_plan["plans"][0]["tasks"]}
    assert "E-URG" in new_ids
    assert "REPLAN_OVERDUE_PRIORITY" in new_plan["reason_codes"]


def test_invalid_trigger_raises_value_error():
    with pytest.raises(ValueError):
        replan(_base_payload(), "unknown_trigger")


def test_explain_plan_returns_catalog_codes():
    plan = optimize_blocks(_base_payload())
    exp = explain_plan(plan)
    assert "CONFIDENCE_BUFFER_APPLIED" in exp["reason_codes"]
    assert all(c in exp["reason_descriptions"] for c in exp["reason_codes"])
