import secrets
import uuid
from app.database import db
from app.auth.security import hash_password, verify_password

GUEST_USERNAME = "guest_viewer"

async def get_user_by_username(username: str):
    return await db.users.find_one({"username": username})

async def get_user_by_id(user_id: str):
    return await db.users.find_one({"user_id": user_id}, {"_id": 0, "hashed_password": 0})

async def create_user(username: str, password: str, role: str, full_name: str = None, department: str = None):
    existing = await get_user_by_username(username)
    if existing:
        return None  # caller turns this into a 409
    user_doc = {
        "user_id": f"USR-{uuid.uuid4().hex[:8]}",
        "username": username,
        "hashed_password": hash_password(password),
        "role": role,
        "full_name": full_name,
        "department": department,
    }
    await db.users.insert_one(user_doc)
    return user_doc

async def authenticate_user(username: str, password: str):
    user = await get_user_by_username(username)
    if not user or not verify_password(password, user["hashed_password"]):
        return None
    return user


async def get_or_create_guest_user():
    user = await get_user_by_username(GUEST_USERNAME)
    if user:
        return user
    # Random unusable password so nobody can log in as guest via /auth/login
    user = await create_user(
        username=GUEST_USERNAME,
        password=secrets.token_urlsafe(32),
        role="Viewer",
        full_name="Guest viewer",
        department=None,
    )
    if user is None:
        return await get_user_by_username(GUEST_USERNAME)
    return user