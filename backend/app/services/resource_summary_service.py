from collections import defaultdict

RESOURCE_SHORTAGE_THRESHOLD_PCT = 50.0
SUMMARY_TYPES = ("Crew", "Machine", "Material")


def quantities(total=0, available=0):
    return {"total": total, "available": available,
            "readiness_pct": round(100 * available / total, 1) if total else None}


async def get_resource_summary(db):
    # Group in MongoDB before joining section metadata. Only grouped results
    # are returned to the application, including a count for unassigned records.
    pipeline = [
        {"$group": {
            "_id": {"section": "$section_id", "type": "$resource_type", "status": "$status"},
            "quantity": {"$sum": "$quantity"}, "records": {"$sum": 1},
        }},
        {"$lookup": {"from": "sections", "localField": "_id.section", "foreignField": "section_id", "as": "section"}},
        {"$unwind": {"path": "$section", "preserveNullAndEmptyArrays": True}},
        {"$project": {"_id": 1, "quantity": 1, "records": 1, "section.division": 1,
                      "section.origin_station": 1, "section.destination_station": 1}},
    ]
    groups = await db.resources.aggregate(pipeline).to_list(length=None)
    overall = [0, 0]
    types = {name: [0, 0] for name in SUMMARY_TYPES}
    statuses = defaultdict(int)
    sections = {}
    unassigned = 0
    for group in groups:
        key = group["_id"]
        sid, kind, status = key.get("section"), key.get("type"), key.get("status") or "Unspecified"
        qty = group["quantity"]
        available = qty if status == "Available" else 0
        metadata = group.get("section") or {}
        division = (metadata.get("division") or "").strip() or "Unassigned"
        if division == "Unassigned":
            unassigned += group["records"]
        overall[0] += qty
        overall[1] += available
        statuses[status] += qty
        if kind in types:
            types[kind][0] += qty
            types[kind][1] += available
        origin, destination = metadata.get("origin_station"), metadata.get("destination_station")
        label = f"{origin}–{destination}" if origin and destination else (sid or "Unassigned section")
        section = sections.setdefault(sid, {"label": label, "types": {}})
        pair = section["types"].setdefault(kind or "Unspecified", [0, 0])
        pair[0] += qty
        pair[1] += available
    shortages = []
    for sid, section in sections.items():
        by_type = {kind: quantities(*pair) for kind, pair in section["types"].items()}
        for kind, pair in by_type.items():
            if pair["available"] == 0 or (pair["total"] > 0 and
                    100 * pair["available"] < RESOURCE_SHORTAGE_THRESHOLD_PCT * pair["total"]):
                shortages.append({"section_id": sid, "section_label": section["label"], "resource_type": kind,
                                  **pair, "reason": f"Only {pair['available']} of {pair['total']} {kind} available"})
    shortages.sort(key=lambda r: (r["available"] / r["total"] if r["total"] else 0,
                                  r["section_id"] or "", r["resource_type"]))
    return {
        "overall": quantities(*overall), "by_type": {k: quantities(*v) for k, v in types.items()},
        "by_status": dict(statuses),
        "unassigned_records": unassigned,
        "shortages": shortages[:10], "shortage_threshold_pct": RESOURCE_SHORTAGE_THRESHOLD_PCT,
    }


async def ensure_resource_summary_indexes(db):
    for field in ("section_id", "status", "resource_type"):
        await db.resources.create_index(field)
