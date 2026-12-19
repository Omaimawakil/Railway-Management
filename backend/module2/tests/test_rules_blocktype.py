"""Rule engine chunk C2b: block-type tests.

Run from the backend folder:   pytest module2/tests/test_rules_blocktype.py -v
"""
import itertools
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from module2.rules import check_block_type, required_block_type  # noqa: E402
from module2.rules import blocktype as B  # noqa: E402


def mk(task_id, dept):
    return {"task_id": task_id, "department": dept, "asset": {}}


ENG, ST, TRD = mk("E", "Engineering"), mk("S", "S&T"), mk("T", "TRD")

# (name, bundle, block type offered, expected ok, expected code)
MATRIX = [
    ("Eng only, Traffic Block", [ENG], "Traffic Block", True, B.BLOCK_TYPE_OK),
    ("S&T only, Signal Disconnection", [ST], "Signal Disconnection", True, B.BLOCK_TYPE_OK),
    ("TRD only, Power Block", [TRD], "Power Block", True, B.BLOCK_TYPE_OK),
    ("two Eng tasks, Traffic Block", [ENG, mk("E2", "Engineering")], "Traffic Block", True, B.BLOCK_TYPE_OK),
    ("Eng + S&T, Integrated Block", [ENG, ST], "Integrated Block", True, B.BLOCK_TYPE_OK),
    ("Eng + S&T + TRD, Integrated Block", [ENG, ST, TRD], "Integrated Block", True, B.BLOCK_TYPE_OK),
    ("Eng only in an Integrated Block (covers it)", [ENG], "Integrated Block", True, B.BLOCK_TYPE_OK),
    ("TRD only in a Traffic Block -> mismatch", [TRD], "Traffic Block", False, B.BLOCK_TYPE_MISMATCH),
    ("Eng only in a Power Block -> mismatch", [ENG], "Power Block", False, B.BLOCK_TYPE_MISMATCH),
    ("S&T only in a Power Block -> mismatch", [ST], "Power Block", False, B.BLOCK_TYPE_MISMATCH),
    ("Eng + S&T in a Traffic Block -> mismatch", [ENG, ST], "Traffic Block", False, B.BLOCK_TYPE_MISMATCH),
    ("Eng + TRD in a Power Block -> mismatch", [ENG, TRD], "Power Block", False, B.BLOCK_TYPE_MISMATCH),
    ("unknown block label", [ENG], "Mystery Block", False, B.BLOCK_TYPE_UNKNOWN),
    ("unknown department", [mk("X", "Telecom")], "Traffic Block", False, B.BLOCK_TYPE_UNKNOWN_DEPT),
    ("empty bundle", [], "Traffic Block", False, B.BLOCK_TYPE_EMPTY),
]


@pytest.mark.parametrize("name,bundle,block_type,ok,code", MATRIX, ids=[m[0] for m in MATRIX])
def test_block_type_matrix(name, bundle, block_type, ok, code):
    res = check_block_type(bundle, block_type)
    assert res.ok is ok
    assert res.code == code


def test_required_block_type():
    assert required_block_type([ENG]) == "Traffic Block"
    assert required_block_type([ST]) == "Signal Disconnection"
    assert required_block_type([TRD]) == "Power Block"
    assert required_block_type([ENG, TRD]) == "Integrated Block"
    assert required_block_type([]) is None
    assert required_block_type([mk("X", "Telecom")]) is None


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


def test_parity_with_rule_planner_block_type_for_every_department_mix():
    rp = _import_rule_planner()
    if rp is None:
        pytest.skip("app.services.rule_planner not importable here")
    assert B.BLOCK_TYPE_BY_DEPT == rp.BLOCK_TYPE_BY_DEPT
    depts = ["Engineering", "S&T", "TRD"]
    for n in (1, 2, 3):
        for combo in itertools.combinations(depts, n):
            bundle = [mk(d, d) for d in combo]
            assert required_block_type(bundle) == rp.block_type_for(bundle), combo
            assert check_block_type(bundle, rp.block_type_for(bundle)).ok
