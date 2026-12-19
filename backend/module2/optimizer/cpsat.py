"""
OR-Tools CP-SAT models for Stage D:
1. `solve_bundle_cpsat`: picks the highest-value compatible subset of ready tasks
   subject to max tasks, max work minutes, pairwise Stage C compatibility,
   forced emergency task, and optional crew pool / fallback constraints.
2. `solve_window_cpsat`: picks the highest-scoring feasible time slot.
"""
from typing import Iterable, List, Optional, Sequence, Set

from ortools.sat.python import cp_model

from module2.rules.compatibility import check_pair


def solve_bundle_cpsat(
    ready_tasks: Sequence[dict],
    rules: Sequence[dict],
    *,
    max_tasks: int = 4,
    max_work_min: int = 240,
    switch_min: int = 5,
    forced_task_ids: Optional[Sequence[str]] = None,
    available_crew: Optional[int] = None,
    exact_task_count: Optional[int] = None,
    max_single_task_min: Optional[int] = None,
    forbidden_task_ids: Optional[Iterable[str]] = None,
) -> List[dict]:
    """Select an optimal compatible bundle of tasks using Google OR-Tools CP-SAT."""
    n = len(ready_tasks)
    if n == 0:
        return []

    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x_{i}") for i in range(n)]

    # Task count constraints
    if exact_task_count is not None:
        model.Add(sum(x) == exact_task_count)
    else:
        model.Add(sum(x) >= 1)
        model.Add(sum(x) <= max_tasks)

    # Work duration cap: sum(est_i * x_i) + switch_min * (sum(x_i) - 1) <= max_work_min
    durations = [int((t.get("est") or {}).get("minutes") or 30) for t in ready_tasks]
    model.Add(sum((durations[i] + switch_min) * x[i] for i in range(n)) <= max_work_min + switch_min)

    if max_single_task_min is not None:
        for i, dur in enumerate(durations):
            if dur > max_single_task_min:
                model.Add(x[i] == 0)

    # Pairwise compatibility from Stage C1
    for i in range(n):
        for j in range(i + 1, n):
            if not check_pair(ready_tasks[i], ready_tasks[j], rules).ok:
                model.Add(x[i] + x[j] <= 1)

    # Forced emergency tasks
    if forced_task_ids:
        for fid in forced_task_ids:
            forced_idx = next((i for i, t in enumerate(ready_tasks) if t.get("task_id") == fid), None)
            if forced_idx is None:
                return []
            model.Add(x[forced_idx] == 1)

    # Optional section crew pool cap
    if available_crew is not None:
        crews = [int((t.get("readiness") or {}).get("required_crew") or 0) for t in ready_tasks]
        model.Add(sum(crews[i] * x[i] for i in range(n)) <= int(available_crew))

    # Optional constraint to avoid repeating the exact same bundle (used for Plan C fallback)
    if forbidden_task_ids:
        forb_set: Set[str] = set(forbidden_task_ids)
        in_forb = [i for i, t in enumerate(ready_tasks) if t.get("task_id") in forb_set]
        not_forb = [i for i in range(n) if i not in in_forb]
        if in_forb:
            model.Add(sum(1 - x[i] for i in in_forb) + sum(x[i] for i in not_forb) >= 1)

    # Objective: maximize maintenance value, with a small duration tie-breaker for efficiency
    values_scaled = [int(round(float(t.get("value") or 0.0) * 1000)) for t in ready_tasks]
    model.Maximize(sum((values_scaled[i] - durations[i] * 5) * x[i] for i in range(n)))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 2.0
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return []

    selected = [ready_tasks[i] for i in range(n) if solver.Value(x[i]) == 1]
    selected.sort(key=lambda t: (-float(t.get("value") or 0.0), str(t.get("task_id", ""))))
    return selected


def solve_window_cpsat(candidates: Sequence[dict]) -> Optional[dict]:
    """Select the highest-scoring feasible time window using CP-SAT."""
    m = len(candidates)
    if m == 0:
        return None

    model = cp_model.CpModel()
    y = [model.NewBoolVar(f"y_{s}") for s in range(m)]
    model.Add(sum(y) == 1)

    # Slight tie-breaker favoring earlier start slots when scores match
    scores_scaled = [int(round(float(c["score"]) * 100000)) - s for s, c in enumerate(candidates)]
    model.Maximize(sum(scores_scaled[s] * y[s] for s in range(m)))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 1.0
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None

    for s in range(m):
        if solver.Value(y[s]) == 1:
            return candidates[s]
    return None
