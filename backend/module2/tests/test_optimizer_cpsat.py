"""Tests for Stage D: CP-SAT bundle & window optimiser + end-to-end optimize_blocks."""
from datetime import datetime, timedelta
from pathlib import Path
import pytest

from module2.optimizer import optimize_blocks, solve_bundle_cpsat, solve_window_cpsat
from module2.rules.compatibility import filter_rules, load_rules_jsonl

T0 = datetime(2026, 3, 10, 6, 0)


def _task(
    tid,
    dept="Engineering",
    defect="Track Geometry",
    severity="High",
    risk_score=75,
    overdue_hours=120,
    est_min=50,
    crew_gap=0,
    required_crew=4,
    material=True,
    machine=True,
):
    return {
        "task_id": tid,
        "section_id": "SEC-01",
        "department": dept,
        "season": "Winter",
        "asset": {"type": defect, "defect_type": defect, "age_years": 12},
        "context": {
            "traffic_density": 70,
            "previous_failures_12m": 2,
            "days_since_service": 90,
            "rail_wear_mm": 4.0,
            "track_vibration": 1.2,
            "ballast_condition": "Fair",
        },
        "schedule": {"is_overdue": overdue_hours > 0, "overdue_hours": overdue_hours},
        "readiness": {
            "crew_available": required_crew - crew_gap,
            "required_crew": required_crew,
            "crew_gap": crew_gap,
            "material_available": material,
            "machine_available": machine,
            "readiness_score": 1.0 if crew_gap == 0 and material and machine else 0.4,
        },
        "labels": {"severity": severity, "risk_score": risk_score},
        "est": {"minutes": est_min, "lower": max(15, est_min - 15), "upper": est_min + 20},
        "value": risk_score / 10.0,
    }


RULES = [
    {
        "rule_id": "JH-RULE-01",
        "dataset": "jharkhand",
        "department_a": "Engineering",
        "task_category_a": "Track Geometry",
        "department_b": "S&T",
        "task_category_b": "Signal Inspection",
        "compatible": True,
        "dependency_rule": "Parallel if work zones do not conflict",
    },
    {
        "rule_id": "JH-RULE-02",
        "dataset": "jharkhand",
        "department_a": "Engineering",
        "task_category_a": "Turnout Defect",
        "department_b": "S&T",
        "task_category_b": "Point Machine",
        "compatible": False,
        "dependency_rule": "Engineering first; S&T testing second",
    },
]


def test_cpsat_respects_max_tasks_and_work_minutes():
    tasks = [_task(f"E-{i}", est_min=80, risk_score=80 - i) for i in range(6)]
    picked = solve_bundle_cpsat(tasks, RULES, max_tasks=4, max_work_min=240)
    # 3 * 80 + 5 * 2 = 250 > 240, so at most 2 tasks fit
    assert len(picked) == 2


def test_cpsat_enforces_incompatibility_and_forced_task():
    tasks = [
        _task("E-TURN", "Engineering", "Turnout Defect", risk_score=95),
        _task("S-PM", "S&T", "Point Machine", risk_score=90),
        _task("E-GEO", "Engineering", "Track Geometry", risk_score=60),
    ]
    picked = solve_bundle_cpsat(tasks, RULES, forced_task_ids=["S-PM"])
    ids = {t["task_id"] for t in picked}
    assert "S-PM" in ids
    assert "E-TURN" not in ids  # forbidden with S-PM


def test_cpsat_window_picks_highest_score():
    cands = [
        {"start": T0, "end": T0 + timedelta(hours=2), "score": 0.42},
        {"start": T0 + timedelta(hours=4), "end": T0 + timedelta(hours=6), "score": 0.89},
    ]
    best = solve_window_cpsat(cands)
    assert best["score"] == 0.89


def test_optimize_blocks_end_to_end_plan_out_shape():
    rules_path = Path(__file__).resolve().parents[2] / "data" / "unified" / "compatibility_rules.jsonl"
    rules = filter_rules(load_rules_jsonl(str(rules_path)), "jharkhand") if rules_path.exists() else RULES

    tasks = [
        _task("S-1", "S&T", "Signal Inspection", severity="Critical", risk_score=90, overdue_hours=500),
        _task("E-1", "Engineering", "Track Geometry", severity="Critical", risk_score=90, overdue_hours=300),
        _task("E-2", "Engineering", "Ballast Deficiency", severity="Low", risk_score=20, overdue_hours=10),
        _task("E-DEFER", "Engineering", "Track Geometry", crew_gap=2),
    ]
    payload = {
        "section": {"section_id": "SEC-001", "traffic_density": 65},
        "start": T0,
        "end": T0 + timedelta(hours=18),
        "tasks": tasks,
        "rules": rules,
        "constraints": {"blocked_windows": [{"start": T0 + timedelta(hours=2), "end": T0 + timedelta(hours=4)}]},
        "departments_with_supervisor": {"Engineering", "S&T"},
    }

    res = optimize_blocks(payload)
    assert res["recommended"] == "A"
    assert len(res["plans"]) >= 2
    plan_a = res["plans"][0]
    assert plan_a["label"] == "A"
    assert plan_a["block_type"] == "Integrated Block"
    assert plan_a["tasks"][0]["department"] == "Engineering"
    assert any(d["task_id"] == "E-DEFER" for d in res["deferred_tasks"])
    assert res["summary"]["tasks_considered"] == 4
    assert res["summary"]["tasks_ready"] == 3
    assert "ML + CP-SAT" in res["method"]
