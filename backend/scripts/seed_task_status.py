import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
from app.database import db

async def main():
    result = await db.maintenance_tasks.update_many(
        {"labels.task_status": {"$exists": False}},
        {"$set": {"labels.task_status": "Pending"}},
    )
    print(f"Updated {result.modified_count} tasks to 'Pending'")

asyncio.run(main())