"""
Stage G comparison script: compares `rule_planner` vs Module 2 (`ML + CP-SAT`)
on sections from the simulated Jharkhand prototype dataset (`data/unified/*.jsonl`).

Run:
    python -m module2.scripts.compare_engines
"""
import copy
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List

from app.services import rule_planner
from app.services.data_service import _shortages
from module2.optimizer.planner import optimize_blocks as ml_optimize
from module2.rules.compatibility import filter_rules, load_rules_jsonl

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "unified"


def _load_jsonl(path: Path, limit: int = 0) -> List[dict]:
    rows: List[dict] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
                if limit and len(rows) >= limit:
                    break
    return rows


def _group_stats(vals: List[float]):
    n = len(vals)
    avg = sum(vals) / n
    std = math.sqrt(sum((x - avg) ** 2 for x in vals) / n)
    return round(avg, 2), round(std, 2), n


def _build_history(block_rows: List[dict], tasks: List[dict]) -> dict:
    by_defect, by_dept_sev, overall = defaultdict(list), defaultdict(list), []
    for t in tasks:
        minutes = (t.get("labels") or {}).get("actual_repair_min")
        if minutes is None:
            continue
        dept, sev = t.get("department"), (t.get("labels") or {}).get("severity")
        by_defect[(dept, (t.get("asset") or {}).get("defect_type"), sev)].append(minutes)
        by_dept_sev[(dept, sev)].append(minutes)
        overall.append(minutes)

    duration_table = {
        "by_defect": {k: _group_stats(v) for k, v in by_defect.items()},
        "by_dept_severity": {k: _group_stats(v) for k, v in by_dept_sev.items()},
        "overall": _group_stats(overall) if overall else (105.0, 40.0, 0),
    }

    bucket, section, minutes_list = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), []
    total = over = 0
    for b in block_rows:
        flag = bool(b.get("overrun_flag"))
        total += 1
        over += int(flag)
        if b.get("resource_readiness_pct") is not None:
            k = rule_planner._readiness_bucket(b["resource_readiness_pct"])
            bucket[k][0] += int(flag)
            bucket[k][1] += 1
        if b.get("section_id"):
            section[b["section_id"]][0] += int(flag)
            section[b["section_id"]][1] += 1
        if flag and b.get("overrun_min"):
            minutes_list.append(int(b["overrun_min"]))

    overrun_stats = {
        "network_rate": (over / total) if total else 0.5,
        "bucket_rates": {k: v[0] / v[1] for k, v in bucket.items() if v[1] >= 20},
        "section_rates": {k: (v[0] / v[1], v[1]) for k, v in section.items()},
    }
    return {
        "duration_table": duration_table,
        "overrun_stats": overrun_stats,
        "overrun_minutes": sorted(minutes_list) or [10, 15, 20, 30],
    }


def _aggregate_trains(rows: List[dict]) -> List[dict]:
    counts = defaultdict(int)
    for r in rows:
        key = (r.get("hour", 0), r.get("train_category", "goods"), r.get("priority", "Medium"))
        counts[key] += 1
    return [{"hour": h, "category": c, "priority": p, "count": n} for (h, c, p), n in counts.items()]


def compare_sections(max_sections: int = 5) -> List[Dict[str, object]]:
    sections = [s for s in _load_jsonl(DATA_DIR / "sections.jsonl") if s.get("dataset") == "jharkhand"]
    tasks = _load_jsonl(DATA_DIR / "maintenance_tasks.jsonl")
    blocks = _load_jsonl(DATA_DIR / "block_history.jsonl")
    trains = _load_jsonl(DATA_DIR / "train_movements.jsonl")
    rules = filter_rules(load_rules_jsonl(str(DATA_DIR / "compatibility_rules.jsonl")), "jharkhand")

    history = _build_history(blocks, tasks)
    network_rows = _aggregate_trains(trains)
    n_sections = max(1, len({r.get("section_id") for r in trains if r.get("section_id")}))
    trains_by_sec = defaultdict(list)
    for r in trains:
        trains_by_sec[r.get("section_id")].append(r)

    by_sec = defaultdict(list)
    for t in tasks:
        if t.get("task_status") not in ("Completed", "Cancelled") and (t.get("labels") or {}).get("maintenance_required"):
            by_sec[t["section_id"]].append(t)

    start = datetime(2026, 3, 10, 6, 0)
    end = start + timedelta(hours=24)
    results: List[Dict[str, object]] = []

    for sec in sections:
        sid = sec["section_id"]
        sec_tasks = by_sec.get(sid, [])[:25]
        if len(sec_tasks) < 2:
            continue
        sec_rows = _aggregate_trains(trains_by_sec.get(sid, []))
        profile = rule_planner.build_profile(sec_rows, network_rows, n_days=365, n_sections=n_sections)
        base_payload = {
            "section": sec,
            "start": start,
            "end": end,
            "rules": rules,
            "duration_table": history["duration_table"],
            "overrun_stats": history["overrun_stats"],
            "overrun_minutes": history["overrun_minutes"],
            "profile": profile,
            "constraints": {},
            "warnings": [],
            "departments_with_supervisor": {"Engineering", "S&T", "TRD"},
            "shortages_fn": _shortages,
        }
        try:
            r_res = rule_planner.optimize_blocks({**base_payload, "tasks": copy.deepcopy(sec_tasks)})
            m_res = ml_optimize({**base_payload, "tasks": copy.deepcopy(sec_tasks)})
        except rule_planner.PlanningError:
            continue

        ra = r_res["plans"][0]
        ma = m_res["plans"][0]
        results.append({
            "section_id": sid,
            "rule_block_min": ra["block_minutes"],
            "ml_block_min": ma["block_minutes"],
            "rule_tasks": len(ra["tasks"]),
            "ml_tasks": len(ma["tasks"]),
            "rule_overrun_pct": ra["overrun_risk_pct"],
            "ml_overrun_pct": ma["overrun_risk_pct"],
            "rule_impact": ra["impact_index"],
            "ml_impact": ma["impact_index"],
            "rule_value_per_min": ra["value_per_block_min"],
            "ml_value_per_min": ma["value_per_block_min"],
        })
        if len(results) >= max_sections:
            break

    return results


def main() -> None:
    rows = compare_sections(max_sections=5)
    print("Rule vs ML+CP-SAT comparison (validated on our simulated Jharkhand prototype dataset)")
    print("-" * 102)
    header = (
        f"{'Section':<10} | {'Block(min) R/M':<14} | {'Tasks R/M':<9} | "
        f"{'Overrun% R/M':<13} | {'Impact R/M':<11} | {'Val/Min R/M'}"
    )
    print(header)
    print("-" * 102)
    for r in rows:
        print(
            f"{r['section_id']:<10} | "
            f"{r['rule_block_min']:>5} / {r['ml_block_min']:<6} | "
            f"{r['rule_tasks']:>3} / {r['ml_tasks']:<3} | "
            f"{r['rule_overrun_pct']:>5.1f} / {r['ml_overrun_pct']:<5.1f} | "
            f"{r['rule_impact']:>4.1f} / {r['ml_impact']:<4.1f} | "
            f"{r['rule_value_per_min']:.3f} / {r['ml_value_per_min']:.3f}"
        )


if __name__ == "__main__":
    main()
