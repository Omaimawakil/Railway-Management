"""Rule engine chunk C1: compatibility tests (pass/fail matrix + parity with the rule planner).

Run from the backend folder:   pytest module2/tests/test_rules_compatibility.py -v
"""
import itertools
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from module2.rules import (  # noqa: E402
    can_add, check_bundle, check_pair, filter_rules, load_rules_jsonl,
)
from module2.rules import compatibility as C  # noqa: E402


def _rule(rid, da, ca, db, cb, ok, dep):
    return {"rule_id": rid, "dataset": "jharkhand", "department_a": da, "task_category_a": ca,
            "department_b": db, "task_category_b": cb, "compatible": ok, "dependency_rule": dep}


JH_RULES = [
    _rule("JH-RULE-01", "Engineering", "Track Geometry", "S&T", "Signal Inspection", True, "Parallel if work zones do not conflict"),
    _rule("JH-RULE-02", "Engineering", "Turnout Defect", "S&T", "Point Machine", False, "Engineering first; S&T testing second"),
    _rule("JH-RULE-03", "Engineering", "Rail Crack", "TRD", "OHE Inspection", False, "Electrical and work-zone safety check required"),
    _rule("JH-RULE-04", "S&T", "Track Circuit", "TRD", "OHE Inspection", False, "Isolation rules apply"),
    _rule("JH-RULE-05", "Engineering", "Ballast Deficiency", "Engineering", "Track Geometry", True, "Ballast before final geometry check"),
    _rule("JH-RULE-06", "TRD", "OHE", "TRD", "Cantilever", True, "Same power block preferred"),
]


def mk(task_id, dept, defect=None, asset_type=None):
    return {"task_id": task_id, "department": dept, "asset": {"defect_type": defect, "type": asset_type}}


# (task a, task b, expected ok, expected code, expected rule_id)
MATRIX = [
    ("Eng geometry + S&T signal -> allowed", mk("A", "Engineering", "Track Geometry"), mk("B", "S&T", "Signal Inspection"), True, C.RULE_ALLOWS, "JH-RULE-01"),
    ("same pair, reversed order -> allowed", mk("B", "S&T", "Signal Inspection"), mk("A", "Engineering", "Track Geometry"), True, C.RULE_ALLOWS, "JH-RULE-01"),
    ("Eng turnout + S&T point machine -> forbidden", mk("A", "Engineering", "Turnout Defect"), mk("B", "S&T", "Point Machine"), False, C.RULE_FORBIDS, "JH-RULE-02"),
    ("Eng rail crack + TRD OHE inspection -> forbidden", mk("A", "Engineering", "Rail Crack"), mk("B", "TRD", "OHE Inspection"), False, C.RULE_FORBIDS, "JH-RULE-03"),
    ("S&T track circuit + TRD OHE inspection -> forbidden", mk("A", "S&T", "Track Circuit"), mk("B", "TRD", "OHE Inspection"), False, C.RULE_FORBIDS, "JH-RULE-04"),
    ("Eng ballast + Eng geometry -> allowed", mk("A", "Engineering", "Ballast Deficiency"), mk("B", "Engineering", "Track Geometry"), True, C.RULE_ALLOWS, "JH-RULE-05"),
    ("TRD OHE + TRD cantilever -> allowed", mk("A", "TRD", "OHE"), mk("B", "TRD", "Cantilever"), True, C.RULE_ALLOWS, "JH-RULE-06"),
    ("category matched through asset.type", mk("A", "TRD", None, "OHE"), mk("B", "TRD", None, "Cantilever"), True, C.RULE_ALLOWS, "JH-RULE-06"),
    ("same department, no rule -> allowed by default", mk("A", "Engineering", "Rail Crack"), mk("B", "Engineering", "Track Geometry"), True, C.SAME_DEPT_DEFAULT, None),
    ("different departments, no rule -> rejected", mk("A", "Engineering", "Rail Crack"), mk("B", "S&T", "Signal Inspection"), False, C.CROSS_DEPT_NO_RULE, None),
    ("task with no category info, cross dept -> rejected", mk("A", "Engineering"), mk("B", "TRD"), False, C.CROSS_DEPT_NO_RULE, None),
]


@pytest.mark.parametrize("name,a,b,ok,code,rule_id", MATRIX, ids=[m[0] for m in MATRIX])
def test_pair_matrix(name, a, b, ok, code, rule_id):
    res = check_pair(a, b, JH_RULES)
    assert res.ok is ok
    assert res.code == code
    assert res.rule_id == rule_id
    if rule_id:
        assert rule_id in res.reason


def test_check_bundle_collects_all_violations():
    bundle = [mk("T1", "Engineering", "Rail Crack"), mk("T2", "TRD", "OHE Inspection"), mk("T3", "S&T", "Signal Inspection")]
    out = check_bundle(bundle, JH_RULES)
    assert out.ok is False
    pairs = {(v.task_a, v.task_b) for v in out.violations}
    assert ("T1", "T2") in pairs            # JH-RULE-03
    assert ("T1", "T3") in pairs            # cross dept, no rule
    assert ("T2", "T3") in pairs            # cross dept, no rule


def test_check_bundle_clean():
    bundle = [mk("T1", "Engineering", "Ballast Deficiency"), mk("T2", "Engineering", "Track Geometry"),
              mk("T3", "S&T", "Signal Inspection")]
    # T2 + T3 allowed (RULE-01); T1 + T3 has no rule across departments -> must be rejected
    out = check_bundle(bundle, JH_RULES)
    assert out.ok is False and [(v.task_a, v.task_b) for v in out.violations] == [("T1", "T3")]
    assert check_bundle(bundle[:2], JH_RULES).ok is True


def test_can_add_reports_first_clash():
    bundle = [mk("T1", "Engineering", "Track Geometry")]
    ok, clash = can_add(bundle, mk("T2", "S&T", "Signal Inspection"), JH_RULES)
    assert ok and clash is None
    ok, clash = can_add(bundle, mk("T3", "TRD", "OHE"), JH_RULES)
    assert not ok and (clash.task_a, clash.task_b) == ("T1", "T3")
    assert clash.result.code == C.CROSS_DEPT_NO_RULE


def test_empty_bundle_and_single_task_are_fine():
    assert check_bundle([], JH_RULES).ok
    assert check_bundle([mk("T1", "TRD", "OHE")], JH_RULES).ok
    assert can_add([], mk("T1", "TRD", "OHE"), JH_RULES)[0]


def test_no_rules_loaded_means_same_department_only():
    assert check_pair(mk("A", "TRD", "OHE"), mk("B", "TRD", "Cantilever"), []).ok
    assert not check_pair(mk("A", "TRD", "OHE"), mk("B", "S&T", "Track Circuit"), []).ok


# ----------------------------------------------------------------- real data file
def _find_rules_file():
    for p in (BACKEND / "data" / "unified" / "compatibility_rules.jsonl",
              Path("/mnt/user-data/uploads/compatibility_rules.jsonl")):
        if p.exists():
            return p
    return None


def test_real_rules_file_loads_and_filters():
    path = _find_rules_file()
    if path is None:
        pytest.skip("compatibility_rules.jsonl not found")
    rules = load_rules_jsonl(str(path))
    assert len(rules) == 12
    jh = filter_rules(rules, "jharkhand")
    assert len(jh) == 6 and all(r["dataset"] == "jharkhand" for r in jh)
    assert len(filter_rules(rules, None)) == 12
    # every pair in the matrix gives the same answer with the real file
    for name, a, b, ok, code, rule_id in MATRIX:
        assert check_pair(a, b, jh).ok is ok, name


# ----------------------------------------------------------------- parity with rule_planner
def _import_rule_planner():
    try:
        from app.services import rule_planner
        return rule_planner
    except Exception:
        pass
    p = Path("/home/claude/parity/rule_planner.py")
    if p.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("rule_planner", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    return None


def test_parity_with_rule_planner_on_every_combination():
    rp = _import_rule_planner()
    if rp is None:
        pytest.skip("app.services.rule_planner not importable here")
    path = _find_rules_file()
    rules = load_rules_jsonl(str(path)) if path else JH_RULES
    depts = ["Engineering", "S&T", "TRD"]
    cats = sorted({r[k] for r in rules for k in ("task_category_a", "task_category_b")} | {"Rail Crack", "Other"})
    tasks = [mk(f"{d}-{c}", d, c) for d in depts for c in cats]
    for rule_set in (rules, filter_rules(rules, "jharkhand"), []):
        for a, b in itertools.product(tasks, repeat=2):
            want_ok, want_reason = rp.compatibility(a, b, rule_set)
            got = check_pair(a, b, rule_set)
            assert (got.ok, got.reason) == (want_ok, want_reason), (a["task_id"], b["task_id"])
