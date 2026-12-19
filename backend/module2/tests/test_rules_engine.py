"""Final Stage C4 pass/fail test matrix for the unified rule engine."""
from datetime import datetime, timedelta
from pathlib import Path
import pytest

from module2.rules.blocktype import BLOCK_TYPE_MISMATCH
from module2.rules.compatibility import CROSS_DEPT_NO_RULE, RULE_FORBIDS, filter_rules, load_rules_jsonl
from module2.rules.corridor import ADJACENT_SECTION_CONFLICT, BLOCKED_WINDOW_OVERLAP, INSUFFICIENT_SEPARATION
from module2.rules.engine import (
    ALL_RULES_PASSED,
    EMPTY_BUNDLE,
    MAX_TASKS_EXCEEDED,
    filter_ready_tasks,
    validate_block,
    validate_bundle,
)
from module2.rules.resources import CREW_POOL_EXCEEDED, CREW_SHORT, MATERIAL_UNAVAILABLE

T0 = datetime(2026, 3, 10, 8, 0)


def _h(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


def _task(task_id, dept, defect, crew_gap=0, material=True, required_crew=4):
    return {
        "task_id": task_id,
        "department": dept,
        "asset": {"type": defect, "defect_type": defect},
        "labels": {"severity": "High"},
        "readiness": {
            "crew_gap": crew_gap,
            "required_crew": required_crew,
            "crew_available": required_crew - crew_gap,
            "material_available": material,
            "machine_available": True,
        },
    }


SAMPLE_RULES = [
    {
        "rule_id": "JH-RULE-01",
        "dataset": "jharkhand",
        "department_a": "Engineering",
        "task_category_a": "Track Geometry",
        "department_b": "S&T",
        "task_category_b": "Signal Testing",
        "compatible": True,
        "dependency_rule": "Parallel if work zones do not conflict",
    },
    {
        "rule_id": "JH-RULE-02",
        "dataset": "jharkhand",
        "department_a": "Engineering",
        "task_category_a": "Turnout Renewal",
        "department_b": "S&T",
        "task_category_b": "Point Machine",
        "compatible": False,
        "dependency_rule": "Engineering first; S&T testing second",
    },
]


@pytest.mark.parametrize(
    "bundle,kwargs,expected_ok,expected_code",
    [
        ([], {}, False, EMPTY_BUNDLE),
        (
            [
                _task("S-1", "S&T", "Signal Testing"),
                _task("E-1", "Engineering", "Track Geometry"),
            ],
            {},
            True,
            ALL_RULES_PASSED,
        ),
        (
            [
                _task("E-1", "Engineering", "Turnout Renewal"),
                _task("S-1", "S&T", "Point Machine"),
            ],
            {},
            False,
            RULE_FORBIDS,
        ),
        (
            [
                _task("E-1", "Engineering", "Track Geometry"),
                _task("T-1", "TRD", "OHE Inspection"),
            ],
            {},
            False,
            CROSS_DEPT_NO_RULE,
        ),
        (
            [_task("E-1", "Engineering", "Track Geometry", crew_gap=2)],
            {},
            False,
            CREW_SHORT,
        ),
        (
            [_task("E-1", "Engineering", "Track Geometry", material=False)],
            {},
            False,
            MATERIAL_UNAVAILABLE,
        ),
        (
            [
                _task("E-1", "Engineering", "Track Geometry", required_crew=5),
                _task("E-2", "Engineering", "Ballast Packing", required_crew=5),
            ],
            {"available_crew": 8},
            False,
            CREW_POOL_EXCEEDED,
        ),
        (
            [
                _task("E-1", "Engineering", "Track Geometry"),
                _task("S-1", "S&T", "Signal Testing"),
            ],
            {"block_type": "Traffic Block"},
            False,
            BLOCK_TYPE_MISMATCH,
        ),
        (
            [_task(f"E-{i}", "Engineering", "Track Geometry") for i in range(5)],
            {},
            False,
            MAX_TASKS_EXCEEDED,
        ),
    ],
    ids=[
        "empty bundle",
        "Eng + S&T compatible -> pass",
        "Eng turnout + S&T point machine -> forbidden",
        "cross dept without rule -> rejected",
        "crew shortage -> rejected",
        "material unavailable -> rejected",
        "crew pool exceeded -> rejected",
        "wrong block type -> rejected",
        "more than 4 tasks -> rejected",
    ],
)
def test_validate_bundle_matrix(bundle, kwargs, expected_ok, expected_code):
    rep = validate_bundle(bundle, SAMPLE_RULES, **kwargs)
    assert rep.ok is expected_ok
    assert rep.code == expected_code


def test_validate_bundle_orders_eng_before_snt():
    bundle = [
        _task("S-1", "S&T", "Signal Testing"),
        _task("E-1", "Engineering", "Track Geometry"),
    ]
    rep = validate_bundle(bundle, SAMPLE_RULES)
    assert rep.ok
    assert rep.block_type == "Integrated Block"
    assert [t["task_id"] for t in rep.ordered_tasks] == ["E-1", "S-1"]


def test_validate_block_collects_bundle_and_corridor_violations():
    bundle = [
        _task("E-1", "Engineering", "Track Geometry", crew_gap=1),
        _task("S-1", "S&T", "Signal Testing"),
    ]
    rep = validate_block(
        bundle,
        SAMPLE_RULES,
        _h(2),
        _h(4),
        blocked_windows=[(_h(3), _h(5))],
    )
    assert not rep.ok
    codes = {v.code for v in rep.violations}
    assert CREW_SHORT in codes
    assert BLOCKED_WINDOW_OVERLAP in codes


def test_validate_block_corridor_rules():
    bundle = [_task("E-1", "Engineering", "Track Geometry")]
    r_sep = validate_block(
        bundle,
        SAMPLE_RULES,
        _h(5),
        _h(7),
        existing_windows=[(_h(2), _h(4))],
        min_separation_min=180,
    )
    assert not r_sep.ok and r_sep.code == INSUFFICIENT_SEPARATION

    r_adj = validate_block(
        bundle,
        SAMPLE_RULES,
        _h(2),
        _h(4),
        section_id="SEC-01",
        adjacent_sections=["SEC-02"],
        active_corridor_blocks=[(_h(3), _h(5), "SEC-02")],
    )
    assert not r_adj.ok and r_adj.code == ADJACENT_SECTION_CONFLICT


def test_filter_ready_tasks_helper():
    tasks = [
        _task("E-1", "Engineering", "Track Geometry"),
        _task("E-2", "Engineering", "Ballast Packing", crew_gap=1),
    ]
    res = filter_ready_tasks(tasks)
    assert [t["task_id"] for t in res.ready] == ["E-1"]
    assert [d.task_id for d in res.deferred] == ["E-2"]


def test_real_jharkhand_rules_with_engine():
    rules_path = Path(__file__).resolve().parents[2] / "data" / "unified" / "compatibility_rules.jsonl"
    if not rules_path.exists():
        pytest.skip("compatibility_rules.jsonl not found")
    rules = filter_rules(load_rules_jsonl(str(rules_path)), "jharkhand")
    bundle = [
        _task("S-1", "S&T", "Signal Inspection"),
        _task("E-1", "Engineering", "Track Geometry"),
    ]
    rep = validate_block(bundle, rules, _h(1), _h(3))
    assert rep.ok
    assert rep.block_type == "Integrated Block"
    assert [t["task_id"] for t in rep.ordered_tasks] == ["E-1", "S-1"]
