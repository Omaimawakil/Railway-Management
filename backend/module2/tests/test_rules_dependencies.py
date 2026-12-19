"""Rule engine chunk C2a: dependency / ordering tests.

Run from the backend folder:   pytest module2/tests/test_rules_dependencies.py -v
"""
import itertools
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from module2.rules import (  # noqa: E402
    check_sequence, dependency_edges, filter_rules, load_rules_jsonl, order_bundle,
)
from module2.rules import dependencies as D  # noqa: E402
from module2.rules.dependencies import first_side  # noqa: E402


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


def ids(seq):
    return [t["task_id"] for t in seq]


# ----------------------------------------------------------------- reading the rule text
@pytest.mark.parametrize("rule_idx,expected", [
    (0, None),   # Parallel ...
    (1, "a"),    # Engineering first; S&T testing second
    (2, None),   # safety check
    (3, None),   # isolation
    (4, "a"),    # Ballast before final geometry check
    (5, None),   # Same power block preferred
])
def test_first_side_on_the_six_jharkhand_rules(rule_idx, expected):
    assert first_side(JH_RULES[rule_idx]) == expected


def test_first_side_reads_side_b_and_generic_wording():
    r = _rule("X", "Engineering", "Track Geometry", "Engineering", "Ballast Deficiency", True, "Ballast work before final geometry check")
    assert first_side(r) == "b"
    r = _rule("X", "S&T", "Sig", "Engineering", "Geo", True, "S&T first, Engineering second")
    assert first_side(r) == "a"
    assert first_side(_rule("X", "A", "B", "C", "D", True, "")) is None
    assert first_side(_rule("X", "Engineering", "Foo", "Engineering", "Bar", True, "Engineering first")) is None  # ambiguous


# ----------------------------------------------------------------- pair matrix
def test_ballast_before_geometry_in_either_input_order():
    ballast, geom = mk("BAL", "Engineering", "Ballast Deficiency"), mk("GEO", "Engineering", "Track Geometry")
    for bundle in ([ballast, geom], [geom, ballast]):
        res = order_bundle(bundle, JH_RULES)
        assert res.ok and ids(res.sequence) == ["BAL", "GEO"]
        assert [(e.first, e.second, e.kind, e.rule_id) for e in res.edges] == [("BAL", "GEO", D.KIND_RULE, "JH-RULE-05")]


def test_engineering_first_rule_02_creates_hard_edge_even_though_pair_is_blocked():
    eng, st = mk("ENG", "Engineering", "Turnout Defect"), mk("ST", "S&T", "Point Machine")
    for bundle in ([eng, st], [st, eng]):
        edges = dependency_edges(bundle, JH_RULES)
        assert [(e.first, e.second, e.kind, e.rule_id) for e in edges] == [("ENG", "ST", D.KIND_RULE, "JH-RULE-02")]


def test_parallel_rule_01_gives_only_a_soft_default_edge():
    eng, st = mk("ENG", "Engineering", "Track Geometry"), mk("ST", "S&T", "Signal Inspection")
    edges = dependency_edges([st, eng], JH_RULES)
    assert [(e.first, e.second, e.kind, e.rule_id) for e in edges] == [("ENG", "ST", D.KIND_DEFAULT, None)]
    assert ids(order_bundle([st, eng], JH_RULES).sequence) == ["ENG", "ST"]


def test_rules_without_order_text_give_no_edge():
    assert dependency_edges([mk("A", "TRD", "OHE"), mk("B", "TRD", "Cantilever")], JH_RULES) == []
    assert dependency_edges([mk("A", "S&T", "Track Circuit"), mk("B", "TRD", "OHE Inspection")], JH_RULES) == []
    assert dependency_edges([mk("A", "Engineering", "Rail Crack"), mk("B", "TRD", "OHE Inspection")], JH_RULES) == []


def test_same_department_no_rule_keeps_original_order():
    bundle = [mk("A", "Engineering", "Rail Crack"), mk("B", "Engineering", "Weld Defect")]
    assert ids(order_bundle(bundle, JH_RULES).sequence) == ["A", "B"]
    assert ids(order_bundle(bundle[::-1], JH_RULES).sequence) == ["B", "A"]


def test_empty_and_single_task():
    assert order_bundle([], JH_RULES).ok
    one = [mk("A", "TRD", "OHE")]
    assert ids(order_bundle(one, JH_RULES).sequence) == ["A"]


# ----------------------------------------------------------------- bigger bundles
def test_three_task_bundle_chain():
    sig, geo, bal = mk("SIG", "S&T", "Signal Inspection"), mk("GEO", "Engineering", "Track Geometry"), mk("BAL", "Engineering", "Ballast Deficiency")
    res = order_bundle([sig, geo, bal], JH_RULES)
    assert res.ok and ids(res.sequence) == ["BAL", "GEO", "SIG"]


def test_hard_cycle_is_reported():
    rules = [_rule("R1", "Engineering", "X", "Engineering", "Y", True, "X before Y"),
             _rule("R2", "Engineering", "Y", "Engineering", "Z", True, "Y before Z"),
             _rule("R3", "Engineering", "Z", "Engineering", "X", True, "Z before X")]
    res = order_bundle([mk("T1", "Engineering", "X"), mk("T2", "Engineering", "Y"), mk("T3", "Engineering", "Z")], rules)
    assert not res.ok and res.code == D.DEPENDENCY_CYCLE
    assert "R1" in res.reason and "R2" in res.reason and "R3" in res.reason


def test_hard_rule_beats_soft_default():
    rules = [_rule("R1", "S&T", "Sig", "Engineering", "Geo", True, "S&T first, Engineering second")]
    eng, st = mk("ENG", "Engineering", "Geo"), mk("ST", "S&T", "Sig")
    res = order_bundle([eng, st], rules)
    assert res.ok and ids(res.sequence) == ["ST", "ENG"]
    assert dependency_edges([eng, st], rules)[0].kind == D.KIND_RULE   # rule edge, so no default edge at all


def test_soft_edge_dropped_when_it_contradicts_a_chain_of_hard_edges():
    # hard: S&T task 'SIG' before Eng 'A' (R1) and Eng 'A' before Eng 'B' (R2).
    # default would want Eng 'B' before S&T 'SIG' -> contradiction, so it must be dropped.
    rules = [_rule("R1", "S&T", "Sig", "Engineering", "A", True, "Sig before A"),
             _rule("R2", "Engineering", "A", "Engineering", "B", True, "A before B")]
    sig, a, b = mk("SIG", "S&T", "Sig"), mk("A", "Engineering", "A"), mk("B", "Engineering", "B")
    res = order_bundle([b, a, sig], rules)
    assert res.ok and ids(res.sequence) == ["SIG", "A", "B"]
    assert [(e.first, e.second) for e in res.dropped_soft] == [("B", "SIG")]


# ----------------------------------------------------------------- checking a given sequence
def test_check_sequence_flags_broken_hard_edge():
    bal, geo = mk("BAL", "Engineering", "Ballast Deficiency"), mk("GEO", "Engineering", "Track Geometry")
    assert check_sequence([bal, geo], JH_RULES).ok
    bad = check_sequence([geo, bal], JH_RULES)
    assert not bad.ok and [(e.first, e.second) for e in bad.violations] == [("BAL", "GEO")]


def test_check_sequence_soft_edge_is_only_a_warning():
    eng, st = mk("ENG", "Engineering", "Track Geometry"), mk("ST", "S&T", "Signal Inspection")
    res = check_sequence([st, eng], JH_RULES)
    assert res.ok and not res.violations and [(e.first, e.second) for e in res.warnings] == [("ENG", "ST")]
    assert check_sequence([eng, st], JH_RULES).warnings == []


def test_order_bundle_output_always_passes_check_sequence():
    cats = [("Engineering", c) for c in ("Ballast Deficiency", "Track Geometry", "Rail Crack", "Turnout Defect")] + \
           [("S&T", c) for c in ("Signal Inspection", "Point Machine", "Track Circuit")] + \
           [("TRD", c) for c in ("OHE", "Cantilever", "OHE Inspection")]
    tasks = [mk(f"{d}-{c}", d, c) for d, c in cats]
    for r in (2, 3):
        for combo in itertools.permutations(tasks, r):
            res = order_bundle(list(combo), JH_RULES)
            assert res.ok
            assert check_sequence(res.sequence, JH_RULES).ok
            assert sorted(ids(res.sequence)) == sorted(ids(combo))


# ----------------------------------------------------------------- real data file
def _find_rules_file():
    for p in (BACKEND / "data" / "unified" / "compatibility_rules.jsonl",
              Path("/mnt/user-data/uploads/compatibility_rules.jsonl")):
        if p.exists():
            return p
    return None


def test_real_rules_file_edges_per_rule():
    path = _find_rules_file()
    if path is None:
        pytest.skip("compatibility_rules.jsonl not found")
    rules = load_rules_jsonl(str(path))
    for dataset in ("jharkhand", "generic"):
        rs = filter_rules(rules, dataset)
        assert len(rs) == 6
        sides = [first_side(r) for r in rs]
        assert sides == [None, "a", None, None, "a", None], dataset   # only rules 02 and 05 carry an order


def test_real_rules_file_ballast_geometry_and_turnout():
    path = _find_rules_file()
    if path is None:
        pytest.skip("compatibility_rules.jsonl not found")
    for rs in (filter_rules(load_rules_jsonl(str(path)), "jharkhand"), load_rules_jsonl(str(path))):
        bal, geo = mk("BAL", "Engineering", "Ballast Deficiency"), mk("GEO", "Engineering", "Track Geometry")
        assert ids(order_bundle([geo, bal], rs).sequence) == ["BAL", "GEO"]
        eng, st = mk("ENG", "Engineering", "Turnout Defect"), mk("ST", "S&T", "Point Machine")
        assert [(e.first, e.kind) for e in dependency_edges([st, eng], rs)] == [("ENG", D.KIND_RULE)]


# ----------------------------------------------------------------- parity with rule_planner
def _import_rule_planner():
    try:
        from app.services import rule_planner
        return rule_planner
    except Exception:
        pass
    for p in (Path("/mnt/user-data/uploads/rule_planner.py"), Path("/home/claude/parity/rule_planner.py")):
        if p.exists():
            import importlib.util
            spec = importlib.util.spec_from_file_location("rule_planner", p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    return None


def test_parity_with_rule_planner_ordering_on_every_pair():
    """Wherever a rule's text says 'X before Y', the new engine orders a pair exactly like
    rule_planner._apply_ordering. (Rules that say 'first' are new: the planner ignores them.)"""
    rp = _import_rule_planner()
    if rp is None:
        pytest.skip("app.services.rule_planner not importable here")
    path = _find_rules_file()
    rules = load_rules_jsonl(str(path)) if path else JH_RULES
    depts = ["Engineering", "S&T", "TRD"]
    cats = sorted({r[k] for r in rules for k in ("task_category_a", "task_category_b")} | {"Rail Crack"})
    tasks = [mk(f"{d}-{c}", d, c) for d in depts for c in cats]
    checked = 0
    for rule_set in (rules, filter_rules(rules, "jharkhand")):
        for a, b in itertools.permutations(tasks, 2):
            edges = [e for e in dependency_edges([a, b], rule_set) if e.kind == D.KIND_RULE]
            if not edges:
                continue
            rule = next(r for r in rule_set if r["rule_id"] == edges[0].rule_id)
            if " before " not in rule["dependency_rule"].lower():
                continue
            want = ids(rp._apply_ordering([a, b], rule_set))
            got = ids(order_bundle([a, b], rule_set).sequence)
            assert got == want, (a["task_id"], b["task_id"])
            checked += 1
    assert checked > 0
