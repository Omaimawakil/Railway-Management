"""
Checks that the data in MongoDB matches the seed files and is internally consistent.
This covers the checklist items "count MongoDB records vs CSV rows", "orphan section_id",
"date types", "severity/status values" and "no duplicate primary IDs".

    python scripts/verify_import.py

Run it from the project root with the venv active. It only reads; it never changes data.
Exit code is 0 when every check passes, 1 otherwise.
"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
import datetime
import json
from collections import Counter
from pathlib import Path

from app.database import db, DB_NAME

DATA = Path(__file__).resolve().parents[1] / "data" / "unified"

# collection -> (seed file, primary key)
COLLECTIONS = {
    "sections": ("sections.jsonl", "section_id"),
    "maintenance_tasks": ("maintenance_tasks.jsonl", "task_id"),
    "train_movements": ("train_movements.jsonl", "movement_id"),
    "block_history": ("block_history.jsonl", "block_id"),
    "resources": ("resources.jsonl", "resource_id"),
    "compatibility_rules": ("compatibility_rules.jsonl", "rule_id"),
    "stations": ("stations.jsonl", "station_name"),   # 5 manually added stations have no station_code
}
SECTION_LINKED = ["maintenance_tasks", "train_movements", "block_history", "resources"]
DATE_FIELDS = [
    ("maintenance_tasks", "schedule", "due_date"),
    ("train_movements", None, "scheduled_entry"),
    ("block_history", None, "block_start"),
]

failures = 0


def report(ok: bool, text: str):
    global failures
    failures += 0 if ok else 1
    print(("PASS  " if ok else "FAIL  ") + text)


def dig(doc, parent, field):
    return (doc.get(parent) or {}).get(field) if parent else doc.get(field)


async def main():
    print(f"Database: {DB_NAME}\n")

    print("1. Record counts: MongoDB vs seed files")
    for name, (filename, _) in COLLECTIONS.items():
        path = DATA / filename
        if not path.exists():
            report(False, f"{name}: seed file {filename} not found")
            continue
        expected = sum(1 for line in open(path, encoding="utf-8") if line.strip())
        actual = await db[name].count_documents({})
        report(actual == expected, f"{name}: MongoDB {actual} / file {expected}")

    print("\n2. Duplicate primary IDs")
    for name, (_, key) in COLLECTIONS.items():
        ids = [d.get(key) async for d in db[name].find({}, {"_id": 0, key: 1})]
        dupes = [i for i, n in Counter(i for i in ids if i is not None).items() if n > 1]
        missing = sum(1 for i in ids if i is None)
        report(not dupes and not missing, f"{name}.{key}: {len(dupes)} duplicate(s), {missing} missing")

    print("\n3. Orphan section_id values (must exist in sections)")
    valid = {s["section_id"] async for s in db.sections.find({}, {"_id": 0, "section_id": 1})}
    for name in SECTION_LINKED:
        bad = Counter()
        async for d in db[name].find({}, {"_id": 0, "section_id": 1}):
            if d.get("section_id") not in valid:
                bad[d.get("section_id")] += 1
        report(not bad, f"{name}: {sum(bad.values())} orphan record(s)" + (f" e.g. {list(bad)[:3]}" if bad else ""))

    print("\n4. Date fields are real dates (so they sort and filter correctly)")
    for name, parent, field in DATE_FIELDS:
        wrong = 0
        async for d in db[name].find({}, {"_id": 0, (f"{parent}.{field}" if parent else field): 1}):
            if not isinstance(dig(d, parent, field), datetime.datetime):
                wrong += 1
        report(wrong == 0, f"{name}.{(parent + '.') if parent else ''}{field}: {wrong} non-date value(s)")

    print("\n5. Label values")
    sev = Counter([(d.get("labels") or {}).get("severity") async for d in db.maintenance_tasks.find({}, {"_id": 0, "labels.severity": 1})])
    report(set(sev) <= {"Low", "Medium", "High", "Critical"}, f"severity values: {dict(sev)}")
    st = Counter([d.get("task_status") async for d in db.maintenance_tasks.find({}, {"_id": 0, "task_status": 1})])
    allowed = {"Pending", "In Progress", "Completed", "Cancelled"}
    report(set(st) <= allowed, f"task_status values: {dict(st)}" + ("   (run scripts/add_task_status.py)" if None in st else ""))
    rs = Counter([d.get("status") async for d in db.resources.find({}, {"_id": 0, "status": 1})])
    print(f"      resource status values (for your information): {dict(rs)}")

    print()
    print("ALL CHECKS PASSED" if not failures else f"{failures} CHECK(S) FAILED")
    sys.exit(1 if failures else 0)


asyncio.run(main())
