"""Tests for Stage E: confidence-aware block buffer sizing."""
from datetime import datetime, timedelta

from module2.optimizer.confidence import bundle_uncertainty_spread, compute_confidence_buffer
from module2.optimizer.planner import optimize_blocks


def _task_with_range(tid, minutes, lower, upper, conf=80.0):
    return {
        "task_id": tid,
        "section_id": "SEC-01",
        "department": "Engineering",
        "season": "Winter",
        "asset": {"type": "Track Geometry", "defect_type": "Track Geometry", "age_years": 10},
        "context": {
            "traffic_density": 60,
            "previous_failures_12m": 2,
            "days_since_service": 60,
            "rail_wear_mm": 4.0,
            "track_vibration": 1.0,
            "ballast_condition": "Fair",
        },
        "schedule": {"is_overdue": True, "overdue_hours": 100},
        "readiness": {
            "crew_available": 4,
            "required_crew": 4,
            "crew_gap": 0,
            "material_available": True,
            "machine_available": True,
            "readiness_score": 1.0,
        },
        "labels": {"severity": "High", "risk_score": 70},
        "est": {"minutes": minutes, "lower": lower, "upper": upper, "confidence_pct": conf},
    }


def test_wider_duration_range_gives_bigger_buffer():
    narrow = [_task_with_range("T-1", 60, 55, 65, conf=92.0)]
    wide = [_task_with_range("T-1", 60, 30, 120, conf=25.0)]

    assert bundle_uncertainty_spread(wide) > bundle_uncertainty_spread(narrow)
    b_narrow = compute_confidence_buffer(narrow, overrun_prob=0.25)
    b_wide = compute_confidence_buffer(wide, overrun_prob=0.25)
    assert b_wide["buffer_minutes"] > b_narrow["buffer_minutes"]


def test_higher_overrun_prob_increases_buffer():
    bundle = [_task_with_range("T-1", 60, 45, 75)]
    low = compute_confidence_buffer(bundle, overrun_prob=0.10)
    high = compute_confidence_buffer(bundle, overrun_prob=0.80)
    assert high["buffer_minutes"] > low["buffer_minutes"]


def test_extra_buffer_is_added_and_bounds_respected():
    bundle = [_task_with_range("T-1", 60, 50, 70)]
    base = compute_confidence_buffer(bundle, overrun_prob=0.30, extra_buffer=0)
    plus = compute_confidence_buffer(bundle, overrun_prob=0.30, extra_buffer=15)
    assert plus["buffer_minutes"] >= base["buffer_minutes"] + 15
    assert base["buffer_minutes"] >= 10


def test_optimize_blocks_includes_confidence_reason():
    t0 = datetime(2026, 3, 10, 6, 0)
    payload = {
        "section": {"section_id": "SEC-001", "traffic_density": 60},
        "start": t0,
        "end": t0 + timedelta(hours=16),
        "tasks": [_task_with_range("E-1", 60, 40, 85)],
        "rules": [],
        "constraints": {},
        "departments_with_supervisor": {"Engineering"},
    }
    res = optimize_blocks(payload)
    reasons_text = " ".join(res["plans"][0]["reasons"]).lower()
    assert "confidence-aware buffer" in reasons_text
