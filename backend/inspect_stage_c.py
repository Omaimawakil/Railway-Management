import json, collections
from pathlib import Path

d = Path("data/unified")

def rows(name):
    with open(d / name, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

print("===== ALL compatibility rules")
for r in rows("compatibility_rules.jsonl"):
    print(json.dumps(r, ensure_ascii=False))

print("\n===== task counts: (department, asset type, defect type)")
pairs, example, power = collections.Counter(), {}, collections.Counter()
for t in rows("maintenance_tasks.jsonl"):
    a = t.get("asset") or {}
    dept = t["department"]
    pairs[(dept, a.get("type"), a.get("defect_type"))] += 1
    rd = t.get("readiness") or {}
    for k in ("power_block_required", "disconnection_required", "tower_wagon_required", "tower_wagon_available"):
        power[(dept, k, rd.get(k))] += 1
    example.setdefault(dept, t)
for k, v in sorted(pairs.items(), key=lambda x: str(x[0])):
    print(k, v)

print("\n===== readiness flags by department (value counts)")
for k, v in sorted(power.items(), key=lambda x: str(x[0])):
    print(k, v)

print("\n===== one example task per department (readiness + schedule only)")
for dept, t in example.items():
    print(dept, json.dumps({"asset": t.get("asset"), "readiness": t.get("readiness")}, ensure_ascii=False))

print("\n===== resources: (type, department, status)")
res = collections.Counter((r["resource_type"], r["department"], r["status"]) for r in rows("resources.jsonl"))
for k, v in sorted(res.items(), key=lambda x: str(x[0])):
    print(k, v)