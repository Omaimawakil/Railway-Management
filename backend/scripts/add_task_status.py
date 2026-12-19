"""
One-time migration: make `task_status` a top-level field on every maintenance task.

 1. If an earlier version stored it as labels.task_status, move it up.
 2. Any task still without a status becomes "Pending".

Safe to run more than once.   python scripts/add_task_status.py   (from the project root, venv active)
"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
from app.database import db


async def main():
    moved = await db.maintenance_tasks.update_many(
        {"labels.task_status": {"$exists": True}},
        {"$rename": {"labels.task_status": "task_status"}},
    )
    filled = await db.maintenance_tasks.update_many(
        {"task_status": {"$exists": False}},
        {"$set": {"task_status": "Pending"}},
    )
    print(f"moved from labels.task_status: {moved.modified_count}")
    print(f"defaulted to Pending:          {filled.modified_count}")

    pipeline = [{"$group": {"_id": "$task_status", "count": {"$sum": 1}}}]
    for row in await db.maintenance_tasks.aggregate(pipeline).to_list(length=None):
        print(f"  {row['_id']}: {row['count']}")


asyncio.run(main())
