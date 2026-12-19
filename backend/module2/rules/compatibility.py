"""
Rule engine, chunk C1: compatibility (can two tasks share one block?).

This is a port of the logic in app/services/rule_planner.py (compatibility + _rule_for), so the
ML/CP-SAT planner starts with exactly the same hard rules as the rule planner. The difference is
that every answer carries a machine-readable `code` and `rule_id`, so the explanation layer
(Stage F) can quote the rule that decided it.

Pure Python. No database, no ML. Input tasks are the nested task documents from MongoDB.
"""
import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

# Result codes (stable strings, used in explanations and tests)
RULE_ALLOWS = "RULE_ALLOWS"                  # a rule explicitly says compatible
RULE_FORBIDS = "RULE_FORBIDS"                # a rule explicitly says NOT compatible
SAME_DEPT_DEFAULT = "SAME_DEPT_DEFAULT"      # same department, no rule restricts it
CROSS_DEPT_NO_RULE = "CROSS_DEPT_NO_RULE"    # different departments, no rule allows it


@dataclass(frozen=True)
class RuleResult:
    ok: bool
    code: str
    reason: str
    rule_id: Optional[str] = None


@dataclass(frozen=True)
class PairCheck:
    task_a: str
    task_b: str
    result: RuleResult


@dataclass
class BundleCheck:
    ok: bool
    violations: List[PairCheck] = field(default_factory=list)


# ----------------------------------------------------------------- loading rules
def load_rules_jsonl(path: str) -> List[dict]:
    """Read compatibility_rules.jsonl (used by tests and offline scripts; the backend passes
    rules in from MongoDB)."""
    rules = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rules.append(json.loads(line))
    return rules


def filter_rules(rules: Sequence[dict], dataset: Optional[str]) -> List[dict]:
    """Keep only the rules of one dataset (e.g. 'jharkhand'). dataset=None keeps all."""
    if dataset is None:
        return list(rules)
    return [r for r in rules if r.get("dataset") == dataset]


# ----------------------------------------------------------------- matching
def _categories(task: dict) -> set:
    asset = task.get("asset") or {}
    return {c for c in (asset.get("defect_type"), asset.get("type")) if c}


def find_rule(a: dict, b: dict, rules: Sequence[dict]) -> Optional[Tuple[dict, str, str]]:
    """Find the first rule covering this pair, in either order.
    Returns (rule, category_that_matched_a, category_that_matched_b)."""
    ca, cb = _categories(a), _categories(b)
    for r in rules:
        if (r["department_a"] == a["department"] and r["department_b"] == b["department"]
                and r["task_category_a"] in ca and r["task_category_b"] in cb):
            return r, r["task_category_a"], r["task_category_b"]
        if (r["department_a"] == b["department"] and r["department_b"] == a["department"]
                and r["task_category_a"] in cb and r["task_category_b"] in ca):
            return r, r["task_category_b"], r["task_category_a"]
    return None


# ----------------------------------------------------------------- checks
def check_pair(a: dict, b: dict, rules: Sequence[dict]) -> RuleResult:
    """Can these two tasks share a block? Same decisions and same wording as rule_planner."""
    found = find_rule(a, b, rules)
    if found:
        r = found[0]
        word = "compatible" if r["compatible"] else "NOT compatible"
        return RuleResult(
            ok=bool(r["compatible"]),
            code=RULE_ALLOWS if r["compatible"] else RULE_FORBIDS,
            reason=f"{r['rule_id']}: {word} ({r['dependency_rule']})",
            rule_id=r["rule_id"],
        )
    if a["department"] == b["department"]:
        return RuleResult(True, SAME_DEPT_DEFAULT, "same department, no restricting rule")
    return RuleResult(False, CROSS_DEPT_NO_RULE, "different departments and no rule allows sharing a block")


def can_add(bundle: Sequence[dict], task: dict, rules: Sequence[dict]) -> Tuple[bool, Optional[PairCheck]]:
    """Can `task` join this bundle? Returns (True, None) or (False, the first clashing pair).
    This is the check the optimiser and the bundle builder will call."""
    for member in bundle:
        res = check_pair(member, task, rules)
        if not res.ok:
            return False, PairCheck(member.get("task_id"), task.get("task_id"), res)
    return True, None


def check_bundle(bundle: Sequence[dict], rules: Sequence[dict]) -> BundleCheck:
    """Check every pair in a finished bundle. Collects all violations, not just the first."""
    violations: List[PairCheck] = []
    for i in range(len(bundle)):
        for j in range(i + 1, len(bundle)):
            res = check_pair(bundle[i], bundle[j], rules)
            if not res.ok:
                violations.append(PairCheck(bundle[i].get("task_id"), bundle[j].get("task_id"), res))
    return BundleCheck(ok=not violations, violations=violations)
