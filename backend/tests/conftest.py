"""
Test setup. The tests NEVER touch your real MongoDB: the Motor client is replaced by an
in-memory mock and loaded from data/unified/*.jsonl, so they are safe to run anywhere.
"""
import asyncio
import datetime
import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "unified"

# Real environment variables win over .env, so these can never point at your real database.
os.environ.update(
    MONGO_URI="mongodb://mock-host:27017",
    DB_NAME="thinksync_test",
    JWT_SECRET_KEY="test-secret-not-for-production",
    CORS_ORIGINS="http://localhost:3000",
)
sys.path.insert(0, str(ROOT))

import motor.motor_asyncio as _motor  # noqa: E402
from mongomock_motor import AsyncMongoMockClient  # noqa: E402

_motor.AsyncIOMotorClient = AsyncMongoMockClient

COLLECTIONS = ["sections", "maintenance_tasks", "resources", "block_history", "train_movements", "compatibility_rules"]
USERS = {
    "admin": ("Admin", None),
    "planner": ("Planner", None),
    "viewer": ("Viewer", None),
    "eng": ("Engineering/S&T/TRD", "Engineering"),
    "st": ("Engineering/S&T/TRD", "S&T"),
    "nodept": ("Engineering/S&T/TRD", None),
}
PASSWORD = "test-pass-123"


def _fix_dates(o):
    if isinstance(o, dict):
        if set(o) == {"$date"}:
            return datetime.datetime.strptime(o["$date"], "%Y-%m-%dT%H:%M:%SZ")
        return {k: _fix_dates(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_fix_dates(x) for x in o]
    return o


@pytest.fixture(scope="session")
def client():
    if not (DATA / "maintenance_tasks.jsonl").exists():
        pytest.skip("data/unified/*.jsonl not found - the tests load the seed data from there")

    from app.database import db
    from app.services.auth_service import create_user

    async def seed():
        for name in COLLECTIONS:
            docs = [_fix_dates(json.loads(line)) for line in open(DATA / f"{name}.jsonl", encoding="utf-8")]
            await db[name].insert_many(docs)
        for username, (role, dept) in USERS.items():
            await create_user(username, PASSWORD, role, department=dept)

    asyncio.run(seed())

    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@pytest.fixture(scope="session")
def auth(client):
    """Authorization headers per test user: auth['admin'], auth['planner'], ..."""
    out = {}
    for username in USERS:
        r = client.post("/api/auth/login", data={"username": username, "password": PASSWORD})
        assert r.status_code == 200, r.text
        out[username] = {"Authorization": "Bearer " + r.json()["access_token"]}
    return out


@pytest.fixture(scope="session")
def mongo():
    """The mock database, for tests that need to look inside it."""
    from app.database import db
    return db


@pytest.fixture(scope="session")
def run_async():
    return asyncio.run
