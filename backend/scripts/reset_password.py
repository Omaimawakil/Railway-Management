"""
List users, or reset a user's password (creates an Admin user if the username doesn't exist).

  python scripts/reset_password.py                       -> lists all usernames and roles
  python scripts/reset_password.py admin                 -> asks for the new password (not saved in shell history)
  python scripts/reset_password.py admin NewPass123      -> sets that user's password

Keep this script for local use only; do not publish it with a deployed system.
"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
import getpass
from app.database import db
from app.auth.security import hash_password
from app.services.auth_service import create_user


async def main():
    if len(sys.argv) == 1:
        users = await db.users.find({}, {"_id": 0, "username": 1, "role": 1, "department": 1}).to_list(length=None)
        if not users:
            print("No users found. Run: python scripts/reset_password.py admin YourNewPassword")
        for u in users:
            print(f"{u['username']:20s} {u['role']:22s} {u.get('department') or ''}")
        return

    if len(sys.argv) not in (2, 3):
        print("Usage: python scripts/reset_password.py <username> [new_password]")
        return

    username = sys.argv[1]
    new_password = sys.argv[2] if len(sys.argv) == 3 else getpass.getpass(f"New password for '{username}': ")
    result = await db.users.update_one(
        {"username": username},
        {"$set": {"hashed_password": hash_password(new_password)}},
    )
    if result.matched_count:
        print(f"Password updated for '{username}'.")
    else:
        await create_user(username, new_password, "Admin", full_name="Prototype Admin")
        print(f"User '{username}' did not exist, created as Admin.")


asyncio.run(main())
