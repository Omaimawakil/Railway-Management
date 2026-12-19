"""
ThinkSync - MongoDB index setup
Run this ONCE, after you have imported all the .jsonl files.

    pip install pymongo
    python setup_indexes.py

Without indexes, MongoDB reads every document on every query. With 30,000
train movements your opportunity-window search would take seconds instead
of milliseconds. Always index before you build the API.
"""

import os
from dotenv import load_dotenv
from pymongo import MongoClient, ASCENDING, DESCENDING, GEOSPHERE

# Uses the same MONGO_URI / DB_NAME as the app (from your .env), so the indexes
# always land in the database the app actually reads.
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME")
if not MONGO_URI or not DB_NAME:
    raise SystemExit("MONGO_URI and DB_NAME must be set in .env")

db = MongoClient(MONGO_URI)[DB_NAME]

INDEXES = {
    "maintenance_tasks": [
        # "show me tasks on this section, newest first"
        [("section_id", ASCENDING), ("event_datetime", DESCENDING)],
        # "show me the overdue critical work" - the priority queue
        [("schedule.is_overdue", ASCENDING), ("labels.risk_score", DESCENDING)],
        [("labels.severity", ASCENDING)],
        [("department", ASCENDING), ("dataset", ASCENDING)],
    ],
    "train_movements": [
        # "which trains cross this section in this time range" - conflict check
        [("section_id", ASCENDING), ("scheduled_entry", ASCENDING)],
        # "how busy is this section at 2 AM" - opportunity window search
        [("section_id", ASCENDING), ("hour", ASCENDING)],
        [("train_category", ASCENDING)],
    ],
    "resources": [
        # "what crew is free on this section during this window"
        [("section_id", ASCENDING), ("available_from", ASCENDING), ("available_to", ASCENDING)],
        [("department", ASCENDING), ("resource_type", ASCENDING)],
    ],
    "block_history": [
        [("section_id", ASCENDING), ("block_start", DESCENDING)],
        [("overrun_flag", ASCENDING)],
    ],
    "sections": [
        [("section_id", ASCENDING)],
        [("division", ASCENDING)],
    ],
    "alerts": [
        # the alert queue: active first, most severe first
        [("status", ASCENDING), ("severity_rank", DESCENDING), ("risk_score", DESCENDING)],
        [("section_id", ASCENDING)],
        [("reference_id", ASCENDING)],
        [("departments", ASCENDING)],
    ],
    "optimized_plans": [
        [("section_id", ASCENDING), ("created_at", DESCENDING)],
    ],
}

# Unique indexes. If one fails, you have duplicate values to clean up first.
UNIQUE_INDEXES = {
    "maintenance_tasks": ["task_id"],
    "alerts": ["alert_id"],
    "optimized_plans": ["plan_id"],
    "users": ["username", "user_id"],
}

for collection, keys in INDEXES.items():
    for key in keys:
        name = db[collection].create_index(key)
        print(f"  {collection:20s} -> {name}")

for collection, fields in UNIQUE_INDEXES.items():
    for field in fields:
        try:
            name = db[collection].create_index([(field, ASCENDING)], unique=True)
            print(f"  {collection:20s} -> {name} (unique)")
        except Exception as e:  # duplicate values already present
            print(f"  {collection:20s} -> FAILED unique index on {field}: {e}")

# Geospatial index so the dashboard can do "sections near this point"
db.stations.create_index([("location", GEOSPHERE)])
db.sections.create_index([("origin_geo", GEOSPHERE)])
print("  stations / sections  -> 2dsphere geo indexes")

print("\nCollection counts:")
for c in sorted(db.list_collection_names()):
    print(f"  {c:22s} {db[c].count_documents({}):>7,}")
