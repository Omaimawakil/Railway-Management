"""Stage G integration & scenario tests for PLANNER_ENGINE=rule|ml and fallback."""
from datetime import datetime, timedelta
from unittest.mock import patch
import pytest

from app.services import optimization_service, rule_planner
from app.services.data_service import _shortages
from app.services.rule_planner import PlanningError

T0 = datetime(2026, 3, 10, 6, 0)


def _sample_payload():
    tasks = [
        {
            "task_id": "E-1",
            "section_id": "SEC-001",
            "department": "Engineering",
            "season": "Winter",
            "asset": {"type": "Track Geometry", "defect_type": "Track Geometry", "age_years": 10},
            "context": {
                "traffic_density": 65,
                "previous_failures_12m": 3,
                "days_since_service": 90,
                "rail_wear_mm": 5.0,
                "track_vibration": 1.3,
                "ballast_condition": "Fair",
            },
            "schedule": {"is_overdue": True, "overdue_hours": 240},
            "readiness": {
                "crew_available": 4,
                "required_crew": 4,
                "crew_gap": 0,
                "material_available": True,
                "machine_available": True,
                "readiness_score": 1.0,
            },
            "labels": {"severity": "Critical", "risk_score": 88},
        },
        {
            "task_id": "S-1",
            "section_id": "SEC-001",
            "department": "S&T",
            "season": "Winter",
            "asset": {"type": "Signal Inspection", "defect_type": "Signal Inspection", "age_years": 8},
            "context": {
                "traffic_density": 65,
                "previous_failures_12m": 2,
                "days_since_service": 60,
                "rail_wear_mm": 2.0,
                "track_vibration": 0.9,
                "ballast_condition": "Good",
            },
            "schedule": {"is_overdue": True, "overdue_hours": 150},
            "readiness": {
                "crew_available": 3,
                "required_crew": 3,
                "crew_gap": 0,
                "material_available": True,
                "machine_available": True,
                "readiness_score": 1.0,
            },
            "labels": {"severity": "High", "risk_score": 76},
        },
    ]
    return {
        "section": {"section_id": "SEC-001", "traffic_density": 65},
        "start": T0,
        "end": T0 + timedelta(hours=16),
        "tasks": tasks,
        "rules": [
            {
                "rule_id": "JH-RULE-01",
                "dataset": "jharkhand",
                "department_a": "Engineering",
                "task_category_a": "Track Geometry",
                "department_b": "S&T",
                "task_category_b": "Signal Inspection",
                "compatible": True,
                "dependency_rule": "Parallel if work zones do not conflict",
            }
        ],
        "duration_table": {
            "by_defect": {},
            "by_dept_severity": {},
            "overall": (50.0, 15.0, 100),
        },
        "overrun_stats": {
            "network_rate": 0.55,
            "bucket_rates": {5: 0.55},
            "section_rates": {"SEC-001": (0.55, 50)},
        },
        "overrun_minutes": [10, 15, 20, 30],
        "profile": {"factor": [1.0] * 24, "trains_per_hour": [1.0] * 24},
        "constraints": {},
        "warnings": [],
        "departments_with_supervisor": {"Engineering", "S&T"},
        "shortages_fn": _shortages,
    }


def test_run_planner_uses_rule_when_configured(monkeypatch):
    monkeypatch.setenv("PLANNER_ENGINE", "rule")
    res = optimization_service._run_planner(_sample_payload())
    assert "Rule-based decision support" in res["method"]


def test_run_planner_uses_ml_when_configured(monkeypatch):
    monkeypatch.setenv("PLANNER_ENGINE", "ml")
    res = optimization_service._run_planner(_sample_payload())
    assert "ML + CP-SAT" in res["method"]
    assert res["recommended"] == "A"
    assert len(res["plans"]) >= 2


def test_run_planner_falls_back_to_rule_on_unexpected_ml_error(monkeypatch):
    monkeypatch.setenv("PLANNER_ENGINE", "ml")
    with patch("module2.optimizer.planner.optimize_blocks", side_effect=RuntimeError("model file missing")):
        res = optimization_service._run_planner(_sample_payload())
    assert "Rule-based decision support" in res["method"]
    assert any("fell back to rule-based planner" in w.lower() for w in res["warnings"])


def test_run_planner_propagates_planning_error(monkeypatch):
    monkeypatch.setenv("PLANNER_ENGINE", "ml")
    payload = _sample_payload()
    payload["tasks"] = []
    with pytest.raises(PlanningError):
        optimization_service._run_planner(payload)
