"""Fast unit tests for the planner's decisions - no database, no API."""
import json
import pathlib
import random

import pytest

from app.services import rule_planner as RP

RULES_FILE = pathlib.Path(__file__).resolve().parents[1] / "data" / "unified" / "compatibility_rules.jsonl"


@pytest.fixture(scope="module")
def rules():
    if not RULES_FILE.exists():
        pytest.skip("compatibility_rules.jsonl not found")
    return [r for r in (json.loads(l) for l in open(RULES_FILE, encoding="utf-8")) if r["dataset"] == "jharkhand"]


def task(dept, defect, asset_type, **extra):
    base = {"department": dept, "asset": {"defect_type": defect, "type": asset_type}}
    base.update(extra)
    return base


def test_ballast_and_track_geometry_may_share_a_block(rules):
    ok, why = RP.compatibility(task("Engineering", "Ballast Deficiency", "Ballast"),
                               task("Engineering", "Track Geometry", "Track"), rules)
    assert ok, why


def test_turnout_and_point_machine_must_not_share_a_block(rules):
    ok, _ = RP.compatibility(task("Engineering", "Turnout Defect", "Turnout"),
                             task("S&T", "Mechanical Jam", "Point Machine"), rules)
    assert not ok


def test_rail_crack_and_ohe_must_not_share_a_block(rules):
    ok, _ = RP.compatibility(task("Engineering", "Rail Crack", "Rail"), task("TRD", "Loose Fitting", "OHE"), rules)
    assert not ok


def test_unlisted_cross_department_pairs_are_not_bundled(rules):
    ok, _ = RP.compatibility(task("Engineering", "Weld Defect", "Rail"), task("S&T", "No Detection", "Signal"), rules)
    assert not ok


def test_unlisted_same_department_pairs_are_allowed(rules):
    ok, _ = RP.compatibility(task("Engineering", "Weld Defect", "Rail"), task("Engineering", "Sleeper Damage", "Sleeper"), rules)
    assert ok


def test_task_value_rises_with_severity_overdue_and_risk():
    def t(sev, overdue, risk):
        return {"labels": {"severity": sev, "risk_score": risk}, "schedule": {"overdue_hours": overdue}}
    assert RP.task_value(t("Critical", 0, 90)) > RP.task_value(t("High", 0, 90)) > RP.task_value(t("Low", 0, 90))
    assert RP.task_value(t("High", 500, 80)) > RP.task_value(t("High", 0, 80))
    assert RP.task_value(t("High", 0, 95)) > RP.task_value(t("High", 0, 50))


def test_duration_estimate_uses_closest_history_then_falls_back():
    table = {"by_defect": {("Engineering", "Rail Crack", "Critical"): (120.0, 20.0, 40)},
             "by_dept_severity": {("Engineering", "High"): (90.0, 30.0, 200)},
             "overall": (105.0, 40.0, 10000)}
    exact = RP.estimate_duration({"department": "Engineering", "asset": {"defect_type": "Rail Crack"}, "labels": {"severity": "Critical"}}, table)
    assert exact["minutes"] == 120 and exact["lower"] == 100 and exact["upper"] == 140
    partial = RP.estimate_duration({"department": "Engineering", "asset": {"defect_type": "Unknown"}, "labels": {"severity": "High"}}, table)
    assert partial["minutes"] == 90 and "department and severity" in partial["basis"]
    none = RP.estimate_duration({"department": "TRD", "asset": {"defect_type": "x"}, "labels": {"severity": "Low"}}, table)
    assert none["minutes"] == 105 and none["basis"] == "all tasks"


def test_overrun_risk_falls_as_readiness_rises():
    stats = {"network_rate": 0.58, "bucket_rates": {40: 0.92, 60: 0.72, 80: 0.56, 100: 0.46}, "section_rates": {}}
    risks = [RP.predict_overrun(p, "S", stats) for p in (45, 65, 85, 100)]
    assert risks == sorted(risks, reverse=True)


def test_overrun_risk_is_adjusted_for_the_section_and_clamped():
    base = {"network_rate": 0.5, "bucket_rates": {80: 0.5}, "section_rates": {}}
    worse = {**base, "section_rates": {"S": (0.9, 500)}}
    better = {**base, "section_rates": {"S": (0.1, 500)}}
    assert RP.predict_overrun(85, "S", worse) > RP.predict_overrun(85, "S", base) > RP.predict_overrun(85, "S", better)
    assert RP.predict_overrun(85, "S", {**base, "bucket_rates": {80: 5.0}}) <= 0.97


def test_buffer_targets_ten_percent_residual_risk_and_respects_the_cap():
    rnd = random.Random(2)
    realistic = sorted(min(78, max(6, int(rnd.lognormvariate(3.0, 0.55)))) for _ in range(3000))
    buffer, residual = RP.overrun_buffer(0.6, realistic)
    assert residual <= 0.101 and RP.MIN_BUFFER_MIN <= buffer <= RP.MAX_BUFFER_MIN
    wide = sorted(random.Random(1).choices(range(6, 79), k=3000))
    assert RP.overrun_buffer(0.97, wide)[0] == RP.MAX_BUFFER_MIN
    more, less_risk = RP.overrun_buffer(0.6, realistic, extra_min=15)
    assert more == buffer + 15 and less_risk < residual


def test_traffic_profile_prefers_quiet_hours():
    rows = [{"hour": 22, "category": "goods", "priority": "Freight", "count": 90},
            {"hour": 10, "category": "goods", "priority": "Freight", "count": 5}]
    profile = RP.build_profile(rows, rows, n_days=100, n_sections=1)
    from datetime import datetime
    busy, _ = RP.window_traffic(profile, datetime(2026, 1, 1, 22, 0), 60)
    quiet, _ = RP.window_traffic(profile, datetime(2026, 1, 1, 10, 0), 60)
    assert quiet < busy


def test_impact_labels():
    assert RP.impact_label(RP.IMPACT_LOW_MAX) == "Low"
    assert RP.impact_label(RP.IMPACT_LOW_MAX + 0.1) == "Medium"
    assert RP.impact_label(RP.IMPACT_MEDIUM_MAX + 0.1) == "High"


def test_bundle_never_mixes_incompatible_tasks(rules):
    def mk(tid, dept, defect, asset, value, minutes):
        t = task(dept, defect, asset, task_id=tid, value=value)
        t["est"] = {"minutes": minutes, "lower": minutes, "upper": minutes}
        return t
    ranked = [mk("A", "Engineering", "Turnout Defect", "Turnout", 10, 60),
              mk("B", "S&T", "Mechanical Jam", "Point Machine", 9, 30),     # forbidden with A
              mk("C", "Engineering", "Weld Defect", "Rail", 8, 30)]          # fine with A
    bundle, skipped = RP.build_bundle(ranked, rules)
    ids = [t["task_id"] for t in bundle]
    assert ids[0] == "A" and "B" not in ids and "B" in skipped
