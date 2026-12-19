"""
Rule engine, chunk C2b: block type (what kind of possession does this bundle need?).

    Engineering only  -> Traffic Block
    S&T only          -> Signal Disconnection
    TRD only          -> Power Block
    two or more depts -> Integrated Block

Same mapping as rule_planner.block_type_for. An Integrated Block covers every single-department
need, so it is always accepted. Anything else must match exactly.
Pure Python.
"""
from typing import Optional, Sequence, Set

from module2.rules.compatibility import RuleResult

INTEGRATED_BLOCK = "Integrated Block"
BLOCK_TYPE_BY_DEPT = {
    "Engineering": "Traffic Block",
    "S&T": "Signal Disconnection",
    "TRD": "Power Block",
}
KNOWN_BLOCK_TYPES = set(BLOCK_TYPE_BY_DEPT.values()) | {INTEGRATED_BLOCK}

# codes
BLOCK_TYPE_OK = "BLOCK_TYPE_OK"
BLOCK_TYPE_MISMATCH = "BLOCK_TYPE_MISMATCH"
BLOCK_TYPE_UNKNOWN = "BLOCK_TYPE_UNKNOWN"
BLOCK_TYPE_UNKNOWN_DEPT = "BLOCK_TYPE_UNKNOWN_DEPT"
BLOCK_TYPE_EMPTY = "BLOCK_TYPE_EMPTY"


def departments(bundle: Sequence[dict]) -> Set[str]:
    return {t.get("department") for t in bundle}


def required_block_type(bundle: Sequence[dict]) -> Optional[str]:
    """The block type this bundle needs, or None if it cannot be decided
    (empty bundle or a department with no known block type)."""
    depts = departments(bundle)
    if not depts or not depts <= set(BLOCK_TYPE_BY_DEPT):
        return None
    return BLOCK_TYPE_BY_DEPT[next(iter(depts))] if len(depts) == 1 else INTEGRATED_BLOCK


def check_block_type(bundle: Sequence[dict], block_type: str) -> RuleResult:
    """Is `block_type` acceptable for this bundle?"""
    if not bundle:
        return RuleResult(False, BLOCK_TYPE_EMPTY, "no tasks, so no block type can be checked")
    unknown = sorted(str(d) for d in departments(bundle) if d not in BLOCK_TYPE_BY_DEPT)
    if unknown:
        return RuleResult(False, BLOCK_TYPE_UNKNOWN_DEPT,
                          f"no block type is defined for department(s): {', '.join(unknown)}")
    if block_type not in KNOWN_BLOCK_TYPES:
        return RuleResult(False, BLOCK_TYPE_UNKNOWN, f"unknown block type '{block_type}'")
    need = required_block_type(bundle)
    if block_type == need or block_type == INTEGRATED_BLOCK:
        return RuleResult(True, BLOCK_TYPE_OK, f"{block_type} covers the work ({', '.join(sorted(departments(bundle)))})")
    return RuleResult(False, BLOCK_TYPE_MISMATCH,
                      f"{', '.join(sorted(departments(bundle)))} work needs a {need}, not a {block_type}")
