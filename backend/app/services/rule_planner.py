"""
Rule-based maintenance block planner  (stand-in for the ML + CP-SAT "Module 2").

Pure Python: no database, no web framework. optimization_service.py loads the data and
passes it in as one clean `payload` dict, so each decision below can later be swapped for an
ML model or a CP-SAT solver without touching the API.

What each decision does today
    task_value        severity weight x overdue factor x risk score
    estimate_duration average historical repair time for the same department/defect/severity
    predict_overrun   historical overrun rate at similar resource readiness, adjusted for the section
    overrun_buffer    extra minutes so the block finishes inside its window ~90% of the time
    traffic profile   historical trains per hour of day (section blended with the whole network)
    compatibility     the compatibility_rules collection; unlisted cross-department pairs are NOT bundled
    optimize_blocks   bundle the most valuable compatible ready tasks, then pick Plan A / B / C windows

Everything here is decision support based on the simulated Jharkhand dataset, not ML.
"""
import math
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

# ----------------------------------------------------------------- settings
SEVERITY_WEIGHT = {"Critical": 10, "High": 6, "Medium": 3, "Low": 1}
PASSENGER_WEIGHT = {"Very High": 3.0, "High": 2.0, "Medium": 1.0}   # how much a train disrupts a block
GOODS_WEIGHT = 1.5

MAX_TASKS_PER_BLOCK = 4
MAX_WORK_MIN = 240            # stop adding tasks to a bundle beyond this much work
DENSITY_TOLERANCE = 0.85      # adding a task must keep value per block minute at >= 85% of before
SHORT_TASK_MIN = 90           # Plan C 'alternate' uses a task at most this long
SETUP_CLEARANCE_MIN = 15      # setup + testing + clearance for every block
PER_TASK_SWITCH_MIN = 5       # moving between tasks of the same department
TARGET_RESIDUAL_RISK = 0.10   # aim for a >= 90% chance of finishing inside the block
MIN_BUFFER_MIN = 10
MAX_BUFFER_MIN = 60
SLOT_MIN = 30                 # window start times are tried every 30 minutes
MIN_SEPARATION_MIN = 180      # Plan B / C must sit at least this far from the plans before them
SECTION_SHRINK_K = 30         # how strongly a section's own overrun history is pulled to the network average
SECTION_PROFILE_WEIGHT = 0.5  # traffic profile = 50% this section, 50% network average

IMPACT_LOW_MAX = 50           # impact_index <= 50 -> Low, <= 65 -> Medium, else High
IMPACT_MEDIUM_MAX = 65

BLOCK_TYPE_BY_DEPT = {
    "Engineering": "Traffic Block",
    "S&T": "Signal Disconnection",
    "TRD": "Power Block",
}

METHOD = (
    "Rule-based decision support on the simulated Jharkhand dataset (not machine learning). "
    "Tasks are ranked by severity, overdue time and risk score; only tasks with crew, material and "
    "machine ready are planned; tasks are bundled only if the compatibility rules allow; block length "
    "= estimated work + setup + an overrun buffer from history; windows are scored by expected train "
    "traffic from historical hour-of-day patterns."
)


class _FallbackPlanningError(Exception):
    def __init__(self, message: str, details=None):
        super().__init__(message)
        self.message = message
        self.details = details


try:
    from module2.optimizer.traffic import PlanningError, impact_label, window_traffic
except ImportError:  # pragma: no cover
    PlanningError = _FallbackPlanningError

    def window_traffic(profile: dict, start: datetime, minutes: int) -> Tuple[float, float]:
        """(average traffic factor, expected trains) over [start, start+minutes)."""
        end = start + timedelta(minutes=minutes)
        cur, factor_min, trains = start, 0.0, 0.0
        while cur < end:
            nxt = min(end, cur.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
            m = (nxt - cur).total_seconds() / 60
            factor_min += profile["factor"][cur.hour] * m
            trains += profile["trains_per_hour"][cur.hour] * m / 60
            cur = nxt
        return factor_min / minutes, trains

    def impact_label(index: float) -> str:
        return "Low" if index <= IMPACT_LOW_MAX else "Medium" if index <= IMPACT_MEDIUM_MAX else "High"


# ----------------------------------------------------------------- tasks
def task_value(task: dict) -> float:
    labels = task.get("labels") or {}
    schedule = task.get("schedule") or {}
    weight = SEVERITY_WEIGHT.get(labels.get("severity"), 1)
    overdue = min(schedule.get("overdue_hours") or 0, 720) / 720
    risk = (labels.get("risk_score") if labels.get("risk_score") is not None else 50) / 100
    return round(weight * (1 + overdue) * risk, 2)


def estimate_duration(task: dict, table: dict) -> dict:
    """Average historical repair time for the closest matching group (needs >= 5 past tasks)."""
    dept = task.get("department")
    defect = (task.get("asset") or {}).get("defect_type")
    sev = (task.get("labels") or {}).get("severity")
    for key, group, basis in (
        ((dept, defect, sev), "by_defect", "same department, defect and severity"),
        ((dept, sev), "by_dept_severity", "same department and severity"),
    ):
        stats = table.get(group, {}).get(key)
        if stats and stats[2] >= 5:
            avg, std, _ = stats
            return {"minutes": round(avg), "lower": max(10, round(avg - std)), "upper": round(avg + std), "basis": basis}
    avg, std, _ = table["overall"]
    return {"minutes": round(avg), "lower": max(10, round(avg - std)), "upper": round(avg + std), "basis": "all tasks"}


# ----------------------------------------------------------------- overrun
def _readiness_bucket(pct: float) -> int:
    return max(40, (int(pct) // 20) * 20)


def predict_overrun(readiness_pct: float, section_id: str, stats: dict) -> float:
    """Probability that a block overruns its plan (0-1)."""
    net = stats["network_rate"]
    base = stats["bucket_rates"].get(_readiness_bucket(readiness_pct), net)
    adjust = 1.0
    sec = stats["section_rates"].get(section_id)
    if sec and net > 0:
        rate, n = sec
        shrunk = (rate * n + net * SECTION_SHRINK_K) / (n + SECTION_SHRINK_K)
        adjust = min(1.3, max(0.7, shrunk / net))
    return round(min(0.97, max(0.05, base * adjust)), 4)


def _exceed_fraction(overrun_minutes: List[int], buffer_min: float) -> float:
    if not overrun_minutes:
        return 0.0
    return (len(overrun_minutes) - bisect_right(overrun_minutes, buffer_min)) / len(overrun_minutes)


def overrun_buffer(risk: float, overrun_minutes: List[int], extra_min: int = 0) -> Tuple[int, float]:
    """Smallest buffer (minutes) that keeps the residual overrun risk at or below the target.
    Returns (buffer_min, residual_risk)."""
    if risk <= TARGET_RESIDUAL_RISK or not overrun_minutes:
        buffer = MIN_BUFFER_MIN
    else:
        q = 1 - TARGET_RESIDUAL_RISK / risk
        idx = min(len(overrun_minutes) - 1, max(0, math.ceil(q * len(overrun_minutes)) - 1))
        buffer = min(MAX_BUFFER_MIN, max(MIN_BUFFER_MIN, overrun_minutes[idx]))
    buffer += extra_min
    return int(buffer), round(risk * _exceed_fraction(overrun_minutes, buffer), 4)


# ----------------------------------------------------------------- traffic
def build_profile(section_rows: list, network_rows: list, n_days: int, n_sections: int) -> dict:
    """Hour-of-day traffic pattern for a section.
    rows: [{"hour", "category", "priority", "count"}]. Returns per-hour factors (1.0 = average hour)
    and expected trains per hour."""
    def per_hour(rows, divisor):
        weighted, raw = [0.0] * 24, [0.0] * 24
        for r in rows:
            w = GOODS_WEIGHT if r["category"] == "goods" else PASSENGER_WEIGHT.get(r["priority"], 1.0)
            weighted[r["hour"]] += w * r["count"] / divisor
            raw[r["hour"]] += r["count"] / divisor
        return weighted, raw

    sec_w, sec_r = per_hour(section_rows, max(1, n_days))
    net_w, net_r = per_hour(network_rows, max(1, n_days) * max(1, n_sections))
    a = SECTION_PROFILE_WEIGHT
    blended_w = [a * s + (1 - a) * n for s, n in zip(sec_w, net_w)]
    blended_r = [a * s + (1 - a) * n for s, n in zip(sec_r, net_r)]
    mean_w = sum(blended_w) / 24 or 1.0
    return {"factor": [w / mean_w for w in blended_w], "trains_per_hour": blended_r}


# (window_traffic and impact_label are imported from module2.optimizer.traffic above)


# ----------------------------------------------------------------- compatibility
def _categories(task: dict) -> set:
    asset = task.get("asset") or {}
    return {c for c in (asset.get("defect_type"), asset.get("type")) if c}


def _rule_for(a: dict, b: dict, rules: list) -> Optional[Tuple[dict, str, str]]:
    """Find a rule covering this pair. Returns (rule, category_matching_a, category_matching_b)."""
    ca, cb = _categories(a), _categories(b)
    for r in rules:
        if r["department_a"] == a["department"] and r["department_b"] == b["department"] \
                and r["task_category_a"] in ca and r["task_category_b"] in cb:
            return r, r["task_category_a"], r["task_category_b"]
        if r["department_a"] == b["department"] and r["department_b"] == a["department"] \
                and r["task_category_a"] in cb and r["task_category_b"] in ca:
            return r, r["task_category_b"], r["task_category_a"]
    return None


def compatibility(a: dict, b: dict, rules: list) -> Tuple[bool, str]:
    """Can these two tasks share a block? Returns (ok, reason)."""
    found = _rule_for(a, b, rules)
    if found:
        r = found[0]
        word = "compatible" if r["compatible"] else "NOT compatible"
        return r["compatible"], f"{r['rule_id']}: {word} ({r['dependency_rule']})"
    if a["department"] == b["department"]:
        return True, "same department, no restricting rule"
    return False, "different departments and no rule allows sharing a block"


def _apply_ordering(bundle: List[dict], rules: list) -> List[dict]:
    """Respect 'X before Y' dependency text between bundled tasks (best effort)."""
    ordered = list(bundle)
    for i in range(len(bundle)):
        for j in range(i + 1, len(bundle)):
            found = _rule_for(bundle[i], bundle[j], rules)
            if not found:
                continue
            rule, cat_i, cat_j = found
            text = rule["dependency_rule"].lower()
            if " before " not in text:
                continue
            left = text.split(" before ")[0]
            first, second = (bundle[i], bundle[j]) if cat_i.lower().split()[0] in left else (bundle[j], bundle[i])
            if ordered.index(first) > ordered.index(second):
                ordered.remove(first)
                ordered.insert(ordered.index(second), first)
    return ordered


# ----------------------------------------------------------------- bundling
def work_minutes(bundle: List[dict]) -> int:
    """Departments work in parallel; tasks within one department run one after another."""
    per_dept = defaultdict(list)
    for t in bundle:
        per_dept[t["department"]].append(t["est"]["minutes"])
    return max(sum(d) + PER_TASK_SWITCH_MIN * (len(d) - 1) for d in per_dept.values())


def block_type_for(bundle: List[dict]) -> str:
    depts = {t["department"] for t in bundle}
    return BLOCK_TYPE_BY_DEPT[next(iter(depts))] if len(depts) == 1 else "Integrated Block"


def build_bundle(ranked: List[dict], rules: list, forced_count: int = 0) -> Tuple[List[dict], Dict[str, str]]:
    """Anchor on the most valuable ready task (and any additional forced tasks), then fill the block."""
    bundle, skipped = [ranked[0]], {}
    for t in ranked[1:forced_count]:
        if len(bundle) >= MAX_TASKS_PER_BLOCK:
            skipped[t["task_id"]] = f"block already has {MAX_TASKS_PER_BLOCK} tasks"
            continue
        clash = None
        for b in bundle:
            ok, why = compatibility(b, t, rules)
            if not ok:
                clash = f"cannot share a block with {b['task_id']} - {why}"
                break
        if clash:
            skipped[t["task_id"]] = clash
            continue
        trial = bundle + [t]
        if work_minutes(trial) > MAX_WORK_MIN:
            skipped[t["task_id"]] = f"would push the work beyond {MAX_WORK_MIN} min"
            continue
        bundle.append(t)

    rest = sorted(ranked[max(1, forced_count):], key=lambda t: (-t["value"] / max(1, t["est"]["minutes"]), t["task_id"]))
    for t in rest:
        if len(bundle) >= MAX_TASKS_PER_BLOCK:
            skipped[t["task_id"]] = f"block already has {MAX_TASKS_PER_BLOCK} tasks"
            continue
        clash = None
        for b in bundle:
            ok, why = compatibility(b, t, rules)
            if not ok:
                clash = f"cannot share a block with {b['task_id']} - {why}"
                break
        if clash:
            skipped[t["task_id"]] = clash
            continue
        trial = bundle + [t]
        if work_minutes(trial) > MAX_WORK_MIN:
            skipped[t["task_id"]] = f"would push the work beyond {MAX_WORK_MIN} min"
            continue
        before = sum(b["value"] for b in bundle) / (work_minutes(bundle) + SETUP_CLEARANCE_MIN)
        after = sum(b["value"] for b in trial) / (work_minutes(trial) + SETUP_CLEARANCE_MIN)
        if after < DENSITY_TOLERANCE * before:
            skipped[t["task_id"]] = "adds too little value for the extra block time"
            continue
        bundle.append(t)
    return bundle, skipped


def choose_fallback_bundle(bundle: List[dict], ready: List[dict]) -> Tuple[List[dict], str]:
    """Plan C must differ from Plan A. If A bundles several tasks, C is the most urgent one alone.
    If A is already a single task, C is the most valuable other task that fits a short block."""
    if len(bundle) > 1:
        return [bundle[0]], "emergency fallback: only the most urgent task, so the block is shorter and easier to fit"
    others = [t for t in ready if t is not bundle[0] and t["est"]["minutes"] <= SHORT_TASK_MIN]
    if others:
        return [others[0]], (f"alternate: the most valuable other task that fits a short block "
                             f"(<= {SHORT_TASK_MIN} min of work); Plan A's task is not covered by this plan")
    return [bundle[0]], "emergency fallback: same urgent task (no shorter alternative task is ready)"


# ----------------------------------------------------------------- windows
def _round_up(minutes: float, step: int = 5) -> int:
    return int(math.ceil(minutes / step) * step)


def _fmt(dt: datetime) -> str:
    return dt.strftime("%a %d %b %H:%M")


def _overlaps(s1, e1, s2, e2) -> bool:
    return s1 < e2 and s2 < e1


def _describe_bundle(label: str, bundle: List[dict], section_id: str, stats: dict,
                     overrun_minutes: List[int], extra_buffer: int) -> dict:
    readiness = sum((t.get("readiness") or {}).get("readiness_score") or 0 for t in bundle) / len(bundle) * 100
    risk = predict_overrun(readiness, section_id, stats)
    buffer, residual = overrun_buffer(risk, overrun_minutes, extra_buffer)
    work = work_minutes(bundle)
    length = _round_up(work + SETUP_CLEARANCE_MIN + buffer)
    value = round(sum(t["value"] for t in bundle), 2)
    return {
        "label": label, "bundle": bundle, "work": work, "buffer": buffer, "length": length,
        "risk": risk, "residual": residual, "readiness": round(readiness, 1), "value": value,
        "block_type": block_type_for(bundle),
    }


def _candidates(info: dict, start: datetime, end: datetime, profile: dict, density: float, blocked: list) -> List[dict]:
    out, length = [], info["length"]
    t = start
    while t + timedelta(minutes=length) <= end:
        t_end = t + timedelta(minutes=length)
        if not any(_overlaps(t, t_end, bs, be) for bs, be in blocked):
            factor, trains = window_traffic(profile, t, length)
            impact = min(100.0, density * factor)
            score = (info["value"] / length) * (1 - impact / 100) * (1 - info["residual"])
            out.append({"start": t, "end": t_end, "impact_index": round(impact, 1), "expected_trains": round(trains, 2),
                        "score": round(score, 4)})
        t += timedelta(minutes=SLOT_MIN)
    out.sort(key=lambda c: (-c["score"], c["start"]))
    return out


def _far_enough(c: dict, taken: List[dict]) -> bool:
    gap = timedelta(minutes=MIN_SEPARATION_MIN)
    return all(c["start"] >= p["end"] + gap or c["end"] <= p["start"] - gap for p in taken)


def _plan_dict(info: dict, win: dict, rules: list, explain_extra: List[str]) -> dict:
    ordered = _apply_ordering(info["bundle"], rules)
    tasks = [{
        "sequence": i + 1, "task_id": t["task_id"], "department": t["department"],
        "defect_type": (t.get("asset") or {}).get("defect_type"),
        "severity": (t.get("labels") or {}).get("severity"),
        "risk_score": (t.get("labels") or {}).get("risk_score"),
        "overdue_hours": (t.get("schedule") or {}).get("overdue_hours"),
        "est_duration_min": t["est"]["minutes"],
        "duration_range_min": [t["est"]["lower"], t["est"]["upper"]],
        "value": t["value"],
    } for i, t in enumerate(ordered)]
    impact = impact_label(win["impact_index"])
    confidence = round(100 * (1 - info["residual"]), 1)
    reasons = [
        f"{impact} traffic impact (index {win['impact_index']}, about {win['expected_trains']} trains expected in the window)",
        f"{len(tasks)} task(s) in one {info['block_type']}: {info['work']} min work + {SETUP_CLEARANCE_MIN} min setup/clearance + {info['buffer']} min overrun buffer",
        f"resource readiness {info['readiness']}%; past blocks at this readiness overran {round(info['risk'] * 100)}% of the time, "
        f"so the buffer gives a {confidence}% chance of finishing inside the block",
    ] + explain_extra
    return {
        "label": info["label"], "start": win["start"], "end": win["end"], "block_minutes": info["length"],
        "work_minutes": info["work"], "buffer_minutes": info["buffer"], "block_type": info["block_type"],
        "impact": impact, "impact_index": win["impact_index"], "expected_trains": win["expected_trains"],
        "overrun_risk_pct": round(info["risk"] * 100, 1), "confidence_pct": confidence,
        "resource_readiness_pct": info["readiness"], "maintenance_value": info["value"],
        "value_per_block_min": round(info["value"] / info["length"], 4), "score": win["score"],
        "tasks": tasks, "reasons": reasons,
    }


# ----------------------------------------------------------------- main entry point
def optimize_blocks(payload: dict) -> dict:
    """payload: section, start, end, tasks, rules, duration_table, overrun_stats, overrun_minutes,
    profile, constraints{blocked_windows, excluded_task_ids, excluded_departments, forced_task_ids, extra_buffer_min}"""
    section, rules = payload["section"], payload["rules"]
    start, end = payload["start"], payload["end"]
    cons = payload.get("constraints") or {}
    excluded_ids = set(cons.get("excluded_task_ids") or [])
    excluded_depts = set(cons.get("excluded_departments") or [])
    forced_ids = list(dict.fromkeys(cons.get("forced_task_ids") or []))
    blocked = [(b["start"], b["end"]) for b in cons.get("blocked_windows") or []]
    extra_buffer = int(cons.get("extra_buffer_min") or 0)

    ready, deferred = [], []
    for t in payload["tasks"]:
        t["value"] = task_value(t)
        t["est"] = estimate_duration(t, payload["duration_table"])
        t["_shortages"] = payload["shortages_fn"]((t.get("readiness") or {}))
        sev = (t.get("labels") or {}).get("severity")
        base = {"task_id": t["task_id"], "department": t["department"], "severity": sev}
        if t["task_id"] in excluded_ids:
            deferred.append({**base, "reason": "excluded by replanning trigger", "value": t["value"]})
        elif t["department"] in excluded_depts:
            deferred.append({**base, "reason": f"{t['department']} resources reported unavailable", "value": t["value"]})
        elif t["_shortages"]:
            deferred.append({**base, "reason": "not ready: " + ", ".join(t["_shortages"]), "value": t["value"]})
        else:
            ready.append(t)

    ready.sort(key=lambda t: (-t["value"], t["task_id"]))
    forced_tasks = []
    for forced_id in forced_ids:
        forced = next((t for t in ready if t["task_id"] == forced_id), None)
        if not forced:
            why = next((d["reason"] for d in deferred if d["task_id"] == forced_id), "task not found among open tasks")
            raise PlanningError(f"Emergency task {forced_id} cannot be planned: {why}")
        ready.remove(forced)
        forced_tasks.append(forced)
    ready = forced_tasks + ready

    if not ready:
        raise PlanningError(
            "No task is ready to be planned in this section for the selected departments",
            {"deferred": deferred[:10]},
        )

    bundle, skipped = build_bundle(ready, rules, forced_count=len(forced_tasks))
    overrun_minutes, stats = payload["overrun_minutes"], payload["overrun_stats"]
    density = section.get("traffic_density") or 60

    c_bundle, c_note = choose_fallback_bundle(bundle, ready)
    infos = {
        "A": _describe_bundle("A", bundle, section["section_id"], stats, overrun_minutes, extra_buffer),
        "B": _describe_bundle("B", bundle, section["section_id"], stats, overrun_minutes, extra_buffer),
        "C": _describe_bundle("C", c_bundle, section["section_id"], stats, overrun_minutes, extra_buffer),
    }

    warnings = list(payload.get("warnings") or [])
    plans, taken = [], []
    notes = {
        "A": ["best overall window for the full bundle"],
        "B": [f"fallback: same work, at least {MIN_SEPARATION_MIN // 60} h away from Plan A"],
        "C": [c_note],
    }
    for label in ("A", "B", "C"):
        info = infos[label]
        cands = _candidates(info, start, end, payload["profile"], density, blocked)
        pick = next((c for c in cands if _far_enough(c, taken)), None)
        if not pick:
            if label == "A":
                raise PlanningError(
                    f"No window of {info['length']} min fits between {_fmt(start)} and {_fmt(end)} "
                    "after the blocked windows are removed. Widen the dates.")
            warnings.append(f"Plan {label}: no further window found at least {MIN_SEPARATION_MIN // 60} h from the earlier plans.")
            continue
        taken.append(pick)
        plans.append(_plan_dict(info, pick, rules, notes[label]))

    for t in ready:
        if t not in bundle:
            deferred.append({"task_id": t["task_id"], "department": t["department"],
                             "severity": (t.get("labels") or {}).get("severity"),
                             "reason": skipped.get(t["task_id"], "not selected"), "value": t["value"]})
    deferred.sort(key=lambda d: (-d["value"], d["task_id"]))
    deferred = [{k: v for k, v in d.items() if k != "value"} for d in deferred[:10]]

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
        "deferred_tasks": deferred,
        "summary": {
            "tasks_considered": len(payload["tasks"]),
            "tasks_ready": len(ready),
            "tasks_not_ready_or_excluded": len(payload["tasks"]) - len(ready),
            "tasks_in_plan_a": len(bundle),
        },
        "method": METHOD,
    }
