"""
Create the first Admin user.

    python scripts/seed_admin.py                 -> asks for a username and password (nothing is stored in the code)
    ADMIN_USERNAME=admin ADMIN_PASSWORD=...      -> non-interactive (for scripts/CI)
"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
import getpass

from app.services.auth_service import create_user


async def main():
    username = os.getenv("ADMIN_USERNAME") or input("Admin username [admin]: ").strip() or "admin"
    password = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Admin password (min 8 characters): ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters.")
    user = await create_user(username, password, "Admin", full_name="Prototype Admin")
    print(f"Created admin '{username}'." if user else f"User '{username}' already exists - use scripts/reset_password.py to change the password.")


asyncio.run(main())
