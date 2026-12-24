import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes import sections, tasks, resources, blocks, traffic
from app.routes import dashboard
from app.routes import alerts
from app.routes import auth
from app.routes import health_map
from app.routes import plans
from app.routes.reports import router as reports_router
from app.logging_config import setup_logging, log_requests
from app.exceptions import register_exception_handlers
from app.database import db
from app.services.resource_summary_service import ensure_resource_summary_indexes

setup_logging()


@asynccontextmanager
async def lifespan(app):
    await ensure_resource_summary_indexes(db)
    yield


app = FastAPI(title="ThinkSync Backend", lifespan=lifespan)

# Comma-separated list in .env, e.g. CORS_ORIGINS=http://localhost:3000,http://localhost:5173
_origins = [o.strip() for o in os.getenv(
    "CORS_ORIGINS", "http://localhost:3000,http://localhost:5173"
).split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.middleware("http")(log_requests)
register_exception_handlers(app)
app.include_router(reports_router, prefix="/api")
app.include_router(auth.router, prefix="/api", tags=["auth"])
app.include_router(alerts.router, prefix="/api", tags=["alerts"])
app.include_router(dashboard.router, prefix="/api", tags=["dashboard"])
app.include_router(health_map.router, prefix="/api", tags=["health-map"])
app.include_router(plans.router, prefix="/api", tags=["plans"])
app.include_router(sections.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
app.include_router(resources.router, prefix="/api")
app.include_router(blocks.router, prefix="/api")
app.include_router(traffic.router, prefix="/api")


@app.get("/api/health")
def health_check():
    return {"status": "ok", "ok": True}
