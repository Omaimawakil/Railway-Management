import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
from app.database import db

async def main():
    # 1. Count tasks per status
    counts = await db.maintenance_tasks.aggregate([
        {"$group": {"_id": "$labels.task_status", "n": {"$sum": 1}}}
    ]).to_list(None)
    print("Status counts:", counts)

    # 2. Show any task that is not 'Pending'
    odd = await db.maintenance_tasks.find(
        {"labels.task_status": {"$ne": "Pending"}},
        {"_id": 0, "task_id": 1, "labels.task_status": 1},
    ).to_list(10)
    print("Not Pending:", odd)

    # 3. Fix any task whose status is missing or null
    fixed = await db.maintenance_tasks.update_many(
        {"$or": [
            {"labels.task_status": None},
            {"labels.task_status": {"$exists": False}},
        ]},
        {"$set": {"labels.task_status": "Pending"}},
    )
    print("Fixed missing/null:", fixed.modified_count)

asyncio.run(main())