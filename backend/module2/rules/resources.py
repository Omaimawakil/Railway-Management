"""
Rule engine, chunk C3a: resource readiness (are crew, material, machine, and tower wagon ready?).

Ported from app/services/data_service._shortages and app/services/rule_planner.optimize_blocks,
with machine-readable codes so the optimiser and explanation layer (Stage F) can quote them.
Pure Python. No database, no ML.
"""
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Sequence

from module2.rules.compatibility import RuleResult

# Result codes
RESOURCE_READY = "RESOURCE_READY"
TASK_EXCLUDED = "TASK_EXCLUDED"
DEPT_UNAVAILABLE = "DEPT_UNAVAILABLE"
CREW_SHORT = "CREW_SHORT"
MATERIAL_UNAVAILABLE = "MATERIAL_UNAVAILABLE"
MACHINE_UNAVAILABLE = "MACHINE_UNAVAILABLE"
TOWER_WAGON_UNAVAILABLE = "TOWER_WAGON_UNAVAILABLE"
MULTIPLE_SHORTAGES = "MULTIPLE_SHORTAGES"
CREW_POOL_EXCEEDED = "CREW_POOL_EXCEEDED"


@dataclass(frozen=True)
class DeferredRecord:
    task_id: str
    department: Optional[str]
    severity: Optional[str]
    code: str
    reason: str
    shortages: List[str] = field(default_factory=list)


@dataclass
class ResourceBundleCheck:
    ok: bool
    ready: List[dict] = field(default_factory=list)
    deferred: List[DeferredRecord] = field(default_factory=list)


def list_shortages(task: dict) -> List[str]:
    """Return human-readable resource shortages for a task (matches data_service._shortages)."""
    r = task.get("readiness") or {}
    out: List[str] = []

    crew_gap = r.get("crew_gap")
    if crew_gap is None:
        avail = r.get("crew_available")
        req = r.get("required_crew")
        if avail is not None and req is not None and avail < req:
            crew_gap = req - avail
    if (crew_gap or 0) > 0:
        out.append(f"Crew short by {crew_gap}")

    if r.get("material_available") is False:
        out.append("Material unavailable")
    if r.get("machine_available") is False:
        out.append("Machine unavailable")
    if r.get("tower_wagon_required") and r.get("tower_wagon_available") is False:
        out.append("Tower wagon unavailable")
    return out


def _shortage_code(shortages: Sequence[str]) -> str:
    if len(shortages) > 1:
        return MULTIPLE_SHORTAGES
    msg = shortages[0]
    if msg.startswith("Crew short"):
        return CREW_SHORT
    if msg.startswith("Material"):
        return MATERIAL_UNAVAILABLE
    if msg.startswith("Machine"):
        return MACHINE_UNAVAILABLE
    return TOWER_WAGON_UNAVAILABLE


def check_task_resources(
    task: dict,
    *,
    excluded_ids: Optional[Iterable[str]] = None,
    excluded_depts: Optional[Iterable[str]] = None,
) -> RuleResult:
    """Check whether a single task can be scheduled given its readiness and active exclusions."""
    tid = task.get("task_id")
    dept = task.get("department")
    excl_ids = set(excluded_ids or ())
    excl_depts = set(excluded_depts or ())

    if tid in excl_ids:
        return RuleResult(False, TASK_EXCLUDED, "excluded by replanning trigger")
    if dept in excl_depts:
        return RuleResult(False, DEPT_UNAVAILABLE, f"{dept} resources reported unavailable")

    shortages = list_shortages(task)
    if shortages:
        return RuleResult(False, _shortage_code(shortages), "not ready: " + ", ".join(shortages))

    return RuleResult(True, RESOURCE_READY, "all required crew, material, and equipment are ready")


def partition_by_resources(
    tasks: Sequence[dict],
    *,
    excluded_ids: Optional[Iterable[str]] = None,
    excluded_depts: Optional[Iterable[str]] = None,
) -> ResourceBundleCheck:
    """Split tasks into ready tasks and deferred records with codes and reasons."""
    ready: List[dict] = []
    deferred: List[DeferredRecord] = []
    for task in tasks:
        res = check_task_resources(task, excluded_ids=excluded_ids, excluded_depts=excluded_depts)
        if res.ok:
            ready.append(task)
        else:
            sev = (task.get("labels") or {}).get("severity")
            deferred.append(
                DeferredRecord(
                    task_id=str(task.get("task_id", "")),
                    department=task.get("department"),
                    severity=sev,
                    code=res.code,
                    reason=res.reason,
                    shortages=list_shortages(task),
                )
            )
    return ResourceBundleCheck(ok=len(deferred) == 0, ready=ready, deferred=deferred)


def check_crew_pool(bundle: Sequence[dict], available_crew: Optional[int]) -> RuleResult:
    """Check that the total required crew for a bundle does not exceed a section crew pool."""
    if available_crew is None:
        return RuleResult(True, RESOURCE_READY, "no crew pool cap supplied")
    needed = sum(int((t.get("readiness") or {}).get("required_crew") or 0) for t in bundle)
    if needed > available_crew:
        return RuleResult(
            False,
            CREW_POOL_EXCEEDED,
            f"bundle requires {needed} crew, but only {available_crew} available in pool",
        )
    return RuleResult(True, RESOURCE_READY, f"bundle crew {needed} fits within pool of {available_crew}")
