import os
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME")

_missing = [n for n, v in (("MONGO_URI", MONGO_URI), ("DB_NAME", DB_NAME)) if not v]
if _missing:
    raise RuntimeError(
        f"Missing required environment variable(s): {', '.join(_missing)}. "
        "Copy .env.example to .env and fill them in."
    )

client = AsyncIOMotorClient(MONGO_URI)
db = client[DB_NAME]
