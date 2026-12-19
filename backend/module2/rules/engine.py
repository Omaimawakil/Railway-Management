"""
Rule engine, chunk C4: unified entry point combining C1 (compatibility), C2 (dependencies +
block type), and C3 (resources + corridor/time-window conflicts).

Both Stage D (CP-SAT optimiser) and Stage F (replanning & explanations) call `validate_bundle`
or `validate_block` so every hard rule is enforced in one place and every failure carries a
machine-readable code and rule_id.
"""
from dataclasses import dataclass, field
from typing import Any, Iterable, List, Optional, Sequence

from module2.rules.blocktype import check_block_type, required_block_type
from module2.rules.compatibility import RuleResult, check_bundle
from module2.rules.corridor import TimeLike, check_window
from module2.rules.dependencies import check_sequence, order_bundle
from module2.rules.resources import (
    ResourceBundleCheck,
    check_crew_pool,
    check_task_resources,
    partition_by_resources,
)

ALL_RULES_PASSED = "ALL_RULES_PASSED"
EMPTY_BUNDLE = "EMPTY_BUNDLE"
MAX_TASKS_EXCEEDED = "MAX_TASKS_EXCEEDED"
DEFAULT_MAX_TASKS_PER_BLOCK = 4


@dataclass
class ValidationReport:
    ok: bool
    code: str
    violations: List[RuleResult] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    block_type: Optional[str] = None
    ordered_tasks: List[dict] = field(default_factory=list)


def filter_ready_tasks(
    tasks: Sequence[dict],
    *,
    excluded_ids: Optional[Iterable[str]] = None,
    excluded_depts: Optional[Iterable[str]] = None,
) -> ResourceBundleCheck:
    """Partition tasks into ready vs deferred using C3 resource & exclusion rules."""
    return partition_by_resources(tasks, excluded_ids=excluded_ids, excluded_depts=excluded_depts)


def validate_bundle(
    bundle: Sequence[dict],
    rules: Sequence[dict],
    *,
    block_type: Optional[str] = None,
    available_crew: Optional[int] = None,
    excluded_ids: Optional[Iterable[str]] = None,
    excluded_depts: Optional[Iterable[str]] = None,
    max_tasks: Optional[int] = DEFAULT_MAX_TASKS_PER_BLOCK,
) -> ValidationReport:
    """Run all bundle-level hard rules (size, resources, compatibility, block type, dependencies)."""
    if not bundle:
        v = RuleResult(False, EMPTY_BUNDLE, "bundle must contain at least one task")
        return ValidationReport(ok=False, code=EMPTY_BUNDLE, violations=[v])

    violations: List[RuleResult] = []
    warnings: List[str] = []

    if max_tasks is not None and len(bundle) > max_tasks:
        violations.append(
            RuleResult(
                False,
                MAX_TASKS_EXCEEDED,
                f"bundle has {len(bundle)} tasks, exceeding max {max_tasks} per block",
            )
        )

    for task in bundle:
        res = check_task_resources(task, excluded_ids=excluded_ids, excluded_depts=excluded_depts)
        if not res.ok:
            tid = task.get("task_id", "?")
            violations.append(RuleResult(False, res.code, f"{tid}: {res.reason}", res.rule_id))

    if available_crew is not None:
        pool_res = check_crew_pool(bundle, available_crew)
        if not pool_res.ok:
            violations.append(pool_res)

    compat = check_bundle(bundle, rules)
    for pair_violation in compat.violations:
        violations.append(pair_violation.result)

    resolved_block_type = block_type if block_type is not None else required_block_type(bundle)
    if block_type is not None:
        bt_res = check_block_type(bundle, block_type)
        if not bt_res.ok:
            violations.append(bt_res)
    elif resolved_block_type is None:
        bt_res = check_block_type(bundle, "")
        if not bt_res.ok:
            violations.append(bt_res)

    order_res = order_bundle(bundle, rules)
    if not order_res.ok:
        violations.append(RuleResult(False, order_res.code, order_res.reason))
        ordered = list(bundle)
    else:
        ordered = order_res.sequence
        seq_check = check_sequence(ordered, rules)
        warnings.extend(seq_check.warnings)

    ok = len(violations) == 0
    code = ALL_RULES_PASSED if ok else violations[0].code
    return ValidationReport(
        ok=ok,
        code=code,
        violations=violations,
        warnings=warnings,
        block_type=resolved_block_type,
        ordered_tasks=ordered,
    )


def validate_block(
    bundle: Sequence[dict],
    rules: Sequence[dict],
    start: TimeLike,
    end: TimeLike,
    *,
    block_type: Optional[str] = None,
    blocked_windows: Iterable[Any] = (),
    existing_windows: Iterable[Any] = (),
    min_separation_min: int = 0,
    horizon_start: Optional[TimeLike] = None,
    horizon_end: Optional[TimeLike] = None,
    section_id: Optional[str] = None,
    adjacent_sections: Iterable[str] = (),
    active_corridor_blocks: Iterable[Any] = (),
    available_crew: Optional[int] = None,
    excluded_ids: Optional[Iterable[str]] = None,
    excluded_depts: Optional[Iterable[str]] = None,
    max_tasks: Optional[int] = DEFAULT_MAX_TASKS_PER_BLOCK,
) -> ValidationReport:
    """Validate both the task bundle and its scheduled time window against all hard rules."""
    report = validate_bundle(
        bundle,
        rules,
        block_type=block_type,
        available_crew=available_crew,
        excluded_ids=excluded_ids,
        excluded_depts=excluded_depts,
        max_tasks=max_tasks,
    )

    win_res = check_window(
        start,
        end,
        blocked_windows=blocked_windows,
        existing_windows=existing_windows,
        min_separation_min=min_separation_min,
        horizon_start=horizon_start,
        horizon_end=horizon_end,
        section_id=section_id,
        adjacent_sections=adjacent_sections,
        active_corridor_blocks=active_corridor_blocks,
    )
    if not win_res.ok:
        report.violations.append(win_res)
        report.ok = False
        if report.code == ALL_RULES_PASSED:
            report.code = win_res.code

    return report
