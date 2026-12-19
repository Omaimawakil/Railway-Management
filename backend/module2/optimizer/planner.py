"""
Stage D main planner: combines ML inference (Stages A/B), hard rules (Stage C),
and Google OR-Tools CP-SAT optimisation (Stage D) behind `optimize_blocks(payload)`.

Returns the exact same dictionary shape as `app.services.rule_planner.optimize_blocks`
so `PlanOut` in FastAPI works without schema changes.
"""
import math
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from module2.config.settings import (
    MAX_BUFFER_MIN,
    MAX_TASKS_PER_BLOCK,
    MAX_WORK_MIN,
    MIN_BUFFER_MIN,
    MIN_SEPARATION_MIN,
    PER_TASK_SWITCH_MIN,
    SETUP_CLEARANCE_MIN,
    SEVERITY_WEIGHT,
    SHORT_TASK_MIN,
    SLOT_MIN,
)
from module2.inference.duration import predict_duration
from module2.inference.goods import forecast_goods
from module2.inference.overrun import predict_overrun
from module2.inference.risk import predict_risk
from module2.optimizer.confidence import compute_confidence_buffer
from module2.optimizer.cpsat import solve_bundle_cpsat, solve_window_cpsat
from module2.optimizer.traffic import PlanningError, impact_label, window_traffic
from module2.rules.corridor import check_window
from module2.rules.dependencies import check_sequence
from module2.rules.engine import filter_ready_tasks, validate_bundle

METHOD = (
    "ML + CP-SAT optimisation on the simulated Jharkhand prototype dataset. "
    "Risk severity/score, repair duration range, overrun probability, and goods traffic are "
    "predicted by scikit-learn models; hard compatibility, dependency, resource, block-type, "
    "and corridor rules are enforced by the Stage C rule engine; Google OR-Tools CP-SAT "
    "selects optimal task bundles and Plan A/B/C maintenance windows."
)


def _round_up(minutes: float, step: int = 5) -> int:
    return int(math.ceil(minutes / step) * step)


def _fmt(dt: datetime) -> str:
    return dt.strftime("%a %d %b %H:%M")


def _ml_task_value(task: dict, risk_pred: dict) -> float:
    schedule = task.get("schedule") or {}
    sev = (task.get("labels") or {}).get("severity") or risk_pred.get("severity") or "Low"
    if risk_pred.get("escalated_by"):
        sev = risk_pred.get("severity") or sev
    weight = SEVERITY_WEIGHT.get(sev, 1)
    overdue = min(schedule.get("overdue_hours") or 0, 720) / 720
    risk_score = risk_pred.get("risk_score")
    if risk_score is None:
        risk_score = (task.get("labels") or {}).get("risk_score")
    risk = (risk_score if risk_score is not None else 50.0) / 100.0
    return round(weight * (1 + overdue) * risk, 2)


def _work_minutes(bundle: List[dict]) -> int:
    if not bundle:
        return 0
    return sum(int(t["est"]["minutes"]) for t in bundle) + PER_TASK_SWITCH_MIN * (len(bundle) - 1)


def _ml_overrun_buffer(overrun_prob: float, extra_buffer: int = 0) -> Tuple[int, float]:
    """Size overrun buffer from ML overrun probability (refined in Stage E with duration width)."""
    base = MIN_BUFFER_MIN + (MAX_BUFFER_MIN - MIN_BUFFER_MIN) * min(1.0, max(0.0, overrun_prob))
    buf = min(MAX_BUFFER_MIN + extra_buffer, max(MIN_BUFFER_MIN, _round_up(base + extra_buffer)))
    residual = max(0.05, round(overrun_prob * (1.0 - 0.85 * (buf / MAX_BUFFER_MIN)), 3))
    return buf, residual


def _describe_bundle(
    label: str,
    bundle: List[dict],
    rules: list,
    extra_buffer: int,
    forced_ids: Optional[List[str]] = None,
) -> dict:
    report = validate_bundle(bundle, rules, max_tasks=MAX_TASKS_PER_BLOCK)
    ordered = list(report.ordered_tasks if report.ordered_tasks else bundle)
    if forced_ids:
        forced_set = set(forced_ids)
        forced_front = [t for t in ordered if t.get("task_id") in forced_set]
        rest = [t for t in ordered if t.get("task_id") not in forced_set]
        if forced_front and rest:
            trial = forced_front + rest
            if check_sequence(trial, rules).ok:
                ordered = trial
    block_type = report.block_type or "Traffic Block"

    readiness = sum((t.get("readiness") or {}).get("readiness_score") or 0 for t in ordered) / len(ordered) * 100
    work = _work_minutes(ordered)
    depts = sorted({t.get("department") for t in ordered if t.get("department")})

    overrun_pred = predict_overrun({
        "planned_duration_min": work + SETUP_CLEARANCE_MIN + 20,
        "tasks_count": len(ordered),
        "departments": depts,
        "resource_readiness_pct": readiness,
        "train_conflicts": 0,
        "block_type": block_type,
    })
    risk = float(overrun_pred["probability"])
    conf_buf = compute_confidence_buffer(ordered, risk, extra_buffer)
    buffer = conf_buf["buffer_minutes"]
    residual = conf_buf["residual_risk"]
    length = _round_up(work + SETUP_CLEARANCE_MIN + buffer)
    value = round(sum(float(t["value"]) for t in ordered), 2)

    return {
        "label": label,
        "bundle": ordered,
        "work": work,
        "buffer": buffer,
        "length": length,
        "risk": risk,
        "residual": residual,
        "uncertainty_spread_min": conf_buf["uncertainty_spread_min"],
        "duration_confidence_pct": conf_buf["duration_confidence_pct"],
        "readiness": round(readiness, 1),
        "value": value,
        "block_type": block_type,
    }


def _choose_fallback_bundle(bundle: List[dict], ready: List[dict], rules: list, forced_ids: List[str]) -> Tuple[List[dict], str]:
    bundle_ids = {t["task_id"] for t in bundle}
    short_alt = solve_bundle_cpsat(
        ready,
        rules,
        exact_task_count=1,
        max_single_task_min=SHORT_TASK_MIN,
        forced_task_ids=forced_ids if forced_ids and len(ready) == 1 else None,
        forbidden_task_ids=bundle_ids,
    )
    if short_alt:
        return short_alt, "alternate: single short task so work still happens in a tight window"

    alt_any = solve_bundle_cpsat(
        ready,
        rules,
        max_tasks=MAX_TASKS_PER_BLOCK,
        max_work_min=MAX_WORK_MIN,
        forbidden_task_ids=bundle_ids,
    )
    if alt_any:
        return alt_any, "alternate: different compatible task subset"

    first = sorted(bundle, key=lambda t: (t["est"]["minutes"], -t["value"]))[0]
    return [first], "alternate: shortest task from Plan A on its own"


def _goods_hour_map(section_id: str, start: datetime, end: datetime) -> Dict[datetime, dict]:
    hours = max(24, int(math.ceil((end - start).total_seconds() / 3600)) + 2)
    fc = forecast_goods(section_id, start, hours=hours)
    return {h["hour_start"]: h for h in fc["hours"]}


def _candidates(
    info: dict,
    start: datetime,
    end: datetime,
    profile: Optional[dict],
    density: float,
    blocked: list,
    taken: list,
    goods_map: Dict[datetime, dict],
) -> List[dict]:
    out, length = [], info["length"]
    t = start
    while t + timedelta(minutes=length) <= end:
        t_end = t + timedelta(minutes=length)
        win_check = check_window(
            t,
            t_end,
            blocked_windows=blocked,
            existing_windows=taken,
            min_separation_min=MIN_SEPARATION_MIN,
            horizon_start=start,
            horizon_end=end,
        )
        if win_check.ok:
            if profile:
                factor, trains = window_traffic(profile, t, length)
                impact = min(100.0, density * factor)
            else:
                h_key = t.replace(minute=0, second=0, microsecond=0)
                g_info = goods_map.get(h_key) or {}
                ratio = float(g_info.get("load_ratio") or 1.0)
                trains = float(g_info.get("goods_expected") or 0.5) * (length / 60.0)
                impact = min(100.0, density * 0.5 * ratio)

            h_key = t.replace(minute=0, second=0, microsecond=0)
            g_label = (goods_map.get(h_key) or {}).get("label", "")
            opp_bonus = 1.05 if g_label == "Opportunity window" else 1.0
            score = (info["value"] / length) * (1 - impact / 100) * (1 - info["residual"]) * opp_bonus
            out.append({
                "start": t,
                "end": t_end,
                "impact_index": round(impact, 1),
                "expected_trains": round(trains, 2),
                "score": round(score, 4),
                "opportunity": g_label == "Opportunity window",
            })
        t += timedelta(minutes=SLOT_MIN)
    return out


def _plan_dict(info: dict, win: dict, explain_extra: List[str]) -> dict:
    ordered = info["bundle"]
    tasks = [{
        "sequence": i + 1,
        "task_id": t["task_id"],
        "department": t["department"],
        "defect_type": (t.get("asset") or {}).get("defect_type"),
        "severity": t["ml_risk"]["severity"],
        "risk_score": t["ml_risk"]["risk_score"],
        "overdue_hours": (t.get("schedule") or {}).get("overdue_hours"),
        "est_duration_min": t["est"]["minutes"],
        "duration_range_min": [t["est"]["lower"], t["est"]["upper"]],
        "value": t["value"],
    } for i, t in enumerate(ordered)]

    impact = impact_label(win["impact_index"])
    confidence = round(100 * (1 - info["residual"]), 1)
    reasons = [
        f"{impact} traffic impact (index {win['impact_index']}, about {win['expected_trains']} trains expected in the window)",
        f"{len(tasks)} task(s) in one {info['block_type']}: {info['work']} min work + {SETUP_CLEARANCE_MIN} min setup/clearance + {info['buffer']} min confidence-aware buffer (duration uncertainty spread {info.get('uncertainty_spread_min', 0)} min)",
        f"resource readiness {info['readiness']}%; baseline ML overrun risk {round(info['risk'] * 100, 1)}% "
        f"reduced by the {info['buffer']} min buffer to {round(info['residual'] * 100, 1)}% residual risk "
        f"({confidence}% confidence of finishing inside the block)",
    ] + explain_extra
    if win.get("opportunity"):
        reasons.append("scheduled inside an ML-detected goods-traffic opportunity window")

    return {
        "label": info["label"],
        "start": win["start"],
        "end": win["end"],
        "block_minutes": info["length"],
        "work_minutes": info["work"],
        "buffer_minutes": info["buffer"],
        "block_type": info["block_type"],
        "impact": impact,
        "impact_index": win["impact_index"],
        "expected_trains": win["expected_trains"],
        "overrun_risk_pct": round(info["risk"] * 100, 1),
        "confidence_pct": confidence,
        "resource_readiness_pct": info["readiness"],
        "maintenance_value": info["value"],
        "value_per_block_min": round(info["value"] / info["length"], 4),
        "score": win["score"],
        "tasks": tasks,
        "reasons": reasons,
    }


def optimize_blocks(payload: dict) -> dict:
    """CP-SAT + ML replacement for rule_planner.optimize_blocks with matching PlanOut shape."""
    section = payload["section"]
    rules = payload["rules"]
    start, end = payload["start"], payload["end"]
    cons = payload.get("constraints") or {}
    excluded_ids = set(cons.get("excluded_task_ids") or [])
    excluded_depts = set(cons.get("excluded_departments") or [])
    forced_ids = list(dict.fromkeys(cons.get("forced_task_ids") or []))
    blocked = [(b["start"], b["end"]) for b in cons.get("blocked_windows") or []]
    extra_buffer = int(cons.get("extra_buffer_min") or 0)
    available_crew = cons.get("available_crew")

    part = filter_ready_tasks(payload["tasks"], excluded_ids=excluded_ids, excluded_depts=excluded_depts)
    ready = part.ready
    by_id = {t.get("task_id"): t for t in payload["tasks"]}
    deferred = []
    for d in part.deferred:
        src = by_id.get(d.task_id) or {}
        deferred.append({
            "task_id": d.task_id,
            "department": d.department,
            "severity": d.severity,
            "reason": d.reason,
            "value": _ml_task_value(src, {}),
        })

    for t in ready:
        t["ml_risk"] = predict_risk(t)
        t["est"] = predict_duration(t)
        t["value"] = _ml_task_value(t, t["ml_risk"])

    for forced_id in forced_ids:
        forced = next((t for t in ready if t["task_id"] == forced_id), None)
        if not forced:
            why = next((d["reason"] for d in deferred if d["task_id"] == forced_id), "task not found among open tasks")
            raise PlanningError(f"Emergency task {forced_id} cannot be planned: {why}")

    if not ready:
        raise PlanningError(
            "No task is ready to be planned in this section for the selected departments",
            {"deferred": deferred[:10]},
        )

    bundle = solve_bundle_cpsat(
        ready,
        rules,
        max_tasks=MAX_TASKS_PER_BLOCK,
        max_work_min=MAX_WORK_MIN,
        switch_min=PER_TASK_SWITCH_MIN,
        forced_task_ids=forced_ids,
        available_crew=available_crew,
    )
    if not bundle:
        raise PlanningError(
            "CP-SAT could not find a feasible compatible bundle within constraints",
            {"deferred": deferred[:10]},
        )

    c_bundle, c_note = _choose_fallback_bundle(bundle, ready, rules, forced_ids)
    infos = {
        "A": _describe_bundle("A", bundle, rules, extra_buffer, forced_ids=forced_ids),
        "B": _describe_bundle("B", bundle, rules, extra_buffer, forced_ids=forced_ids),
        "C": _describe_bundle("C", c_bundle, rules, extra_buffer, forced_ids=forced_ids),
    }

    warnings = list(payload.get("warnings") or [])
    density = section.get("traffic_density") or 60
    goods_map = _goods_hour_map(section["section_id"], start, end)

    plans, taken = [], []
    notes = {
        "A": ["best overall window for the CP-SAT optimal bundle"],
        "B": [f"fallback: same work, at least {MIN_SEPARATION_MIN // 60} h away from Plan A"],
        "C": [c_note],
    }

    for label in ("A", "B", "C"):
        info = infos[label]
        cands = _candidates(info, start, end, payload.get("profile"), density, blocked, taken, goods_map)
        pick = solve_window_cpsat(cands)
        if not pick:
            if label == "A":
                raise PlanningError(
                    f"No window of {info['length']} min fits between {_fmt(start)} and {_fmt(end)} "
                    "after blocked windows are removed. Widen the dates."
                )
            warnings.append(
                f"Plan {label}: no further window found at least {MIN_SEPARATION_MIN // 60} h from the earlier plans."
            )
            continue
        taken.append((pick["start"], pick["end"]))
        plans.append(_plan_dict(info, pick, notes[label]))

    selected_ids = {t["task_id"] for t in bundle}
    for t in ready:
        if t["task_id"] not in selected_ids:
            deferred.append({
                "task_id": t["task_id"],
                "department": t["department"],
                "severity": t["ml_risk"]["severity"],
                "reason": "not selected by CP-SAT optimiser (capacity or compatibility)",
                "value": t["value"],
            })
    deferred.sort(key=lambda d: (0 if d["task_id"] in excluded_ids else 1, -d["value"], d["task_id"]))
    deferred_out = [{k: v for k, v in d.items() if k != "value"} for d in deferred[:10]]

    for d in sorted({t["department"] for t in plans[0]["tasks"]}):
        if d not in (payload.get("departments_with_supervisor") or set()):
            warnings.append(f"No available supervisor resource recorded for {d} in this section - confirm before the block.")

    a = plans[0]
    explanation = (
        f"Plan A: {_fmt(a['start'])}-{a['end'].strftime('%H:%M')} - {a['impact']} traffic impact, "
        f"{len(a['tasks'])} task(s) bundled, {a['resource_readiness_pct']}% resource readiness, "
        f"{a['confidence_pct']}% chance of finishing inside the block."
    )
    return {
        "recommended": "A",
        "plans": plans,
        "explanation": explanation,
        "warnings": warnings,
        "deferred_tasks": deferred_out,
        "summary": {
            "tasks_considered": len(payload["tasks"]),
            "tasks_ready": len(ready),
            "tasks_not_ready_or_excluded": len(payload["tasks"]) - len(ready),
            "tasks_in_plan_a": len(bundle),
        },
        "method": METHOD,
    }
