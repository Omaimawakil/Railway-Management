"""Scenario tests for the four ML models. They need the trained .joblib files:
    python -m module2.training.train_all
Run:  pytest module2/tests -v
"""
from datetime import datetime

import pytest

from module2.config import settings as S
from module2.inference import (ModelNotTrainedError, forecast_goods, opportunity_windows, predict_duration,
                               predict_overrun, predict_risk)

if not (S.MODELS_DIR / "risk_model.joblib").exists():
    pytest.skip("models not trained yet (python -m module2.training.train_all)", allow_module_level=True)


def task(**over):
    t = {
        "task_id": "T-1", "department": "Engineering", "season": "Summer",
        "asset": {"type": "Rail", "defect_type": "Turnout Defect", "age_years": 12},
        "context": {"traffic_density": 65, "previous_failures_12m": 2, "days_since_service": 14,
                    "rail_wear_mm": 3.8, "track_vibration": 7.6, "ballast_condition": "Good"},
        "schedule": {"overdue_hours": 96},
        "readiness": {"crew_available": 10, "required_crew": 9, "crew_gap": 0, "material_available": True,
                      "machine_available": True, "readiness_score": 1.0},
    }
    for k, v in over.items():
        t[k] = {**t[k], **v} if isinstance(v, dict) else v
    return t


def test_risk_output_shape_and_ranges():
    r = predict_risk(task())
    assert 0 <= r["risk_score"] <= 100 and 0 <= r["confidence"] <= 100
    assert r["severity"] in S.SEVERITY_ORDER and abs(sum(r["probabilities"].values()) - 1) < 0.01


def test_more_overdue_and_failures_means_higher_risk():
    low = predict_risk(task(schedule={"overdue_hours": 0}, context={"previous_failures_12m": 0}))
    high = predict_risk(task(schedule={"overdue_hours": 500}, context={"previous_failures_12m": 5}))
    assert high["risk_score"] > low["risk_score"]


def test_hard_rule_escalates_even_if_ml_is_lower():
    t = task(context={"previous_failures_12m": 7, "rail_wear_mm": 3.0}, schedule={"overdue_hours": 0},
             asset={"age_years": 1})
    r = predict_risk(t)
    assert "SAFE-02" in r["escalated_by"]
    assert S.SEVERITY_ORDER.index(r["severity"]) >= S.SEVERITY_ORDER.index("High")
    assert r["risk_score"] >= S.SEVERITY_SCORE_FLOOR["High"]


def test_rule_never_lowers_severity():
    r = predict_risk(task(context={"previous_failures_12m": 6}, schedule={"overdue_hours": 600}))
    assert S.SEVERITY_ORDER.index(r["severity"]) >= S.SEVERITY_ORDER.index(r["ml_severity"])


def test_missing_and_unknown_values_do_not_crash():
    t = {"department": "S&T", "asset": {"defect_type": "Never Seen Before"}}
    assert predict_risk(t)["severity"] in S.SEVERITY_ORDER
    d = predict_duration(t)
    assert d["lower"] <= d["minutes"] <= d["upper"]


def test_duration_range_and_confidence():
    d = predict_duration(task())
    assert S.MIN_REPAIR_MIN <= d["lower"] <= d["minutes"] <= d["upper"] and 0 <= d["confidence_pct"] <= 100


def test_duration_resource_sensitivity_is_reported():
    """Prints how much the prediction moves when crew/machine/material are removed.
    The model is only asserted to stay valid: whether it moves depends on the dataset."""
    base = predict_duration(task())["minutes"]
    for name, res in {"crew short": {"crew_available": 3}, "no machine": {"machine_available": False},
                      "no material": {"material_available": False}}.items():
        d = predict_duration(task(), res)
        print(f"  {name:12s}: {base} -> {d['minutes']} min")
        assert d["lower"] <= d["minutes"] <= d["upper"]


def block(readiness=80, conflicts=2, planned=90):
    return {"planned_duration_min": planned, "tasks_count": 2, "departments": ["Engineering"],
            "resource_readiness_pct": readiness, "train_conflicts": conflicts, "block_type": "Traffic Block"}


def test_overrun_risk_falls_with_readiness_and_rises_with_conflicts():
    assert predict_overrun(block(readiness=95))["probability"] < predict_overrun(block(readiness=55))["probability"]
    assert predict_overrun(block(conflicts=0))["probability"] < predict_overrun(block(conflicts=4))["probability"]


def test_overrun_output():
    r = predict_overrun(block())
    assert 0 <= r["probability"] <= 1 and r["label"] in ("Low", "Medium", "High")


def test_goods_forecast_night_busier_than_day_and_opportunity_found():
    f = forecast_goods("JH-DHN-008", datetime(2026, 4, 6, 0))
    by_hour = {h["hour_start"].hour: h["goods_expected"] for h in f["hours"]}
    assert by_hour[2] > by_hour[12]
    assert len(f["hours"]) == 24 and f["opportunity_hours"]
    w = opportunity_windows("JH-DHN-008", datetime(2026, 4, 6), min_hours=3)
    assert w and w[0]["hours"] >= 3


def test_goods_unknown_section_still_works():
    assert forecast_goods("NOPE-999", datetime(2026, 4, 6, 8), 6)["known_section"] is False
