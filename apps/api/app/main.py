"""
SmartNRW API — entrypoint.

Registers authentication, zones, readings, NRW calculation, AI
anomaly detection, data sources, alerts, maintenance, background
worker control, device management, and hardware ingestion routes,
plus health checks (/health, /health/full).
"""
import os
from datetime import datetime, timezone

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db, engine
from app.api.routes_auth import router as auth_router
from app.api.routes_zones import router as zones_router
from app.api.routes_readings import router as readings_router
from app.api.routes_nrw import router as nrw_router
from app.api.routes_ai import router as ai_router
from app.api.routes_data_sources import router as data_sources_router
from app.api.routes_alerts import router as alerts_router
from app.api.routes_maintenance import router as maintenance_router
from app.api.routes_worker import router as worker_router
from app.api.routes_devices import router as devices_router
from app.api.routes_hardware import router as hardware_router
from app.api.routes_users import router as users_router
from app.api.routes_hydraulics import router as hydraulics_router
from app.api.routes_live import router as live_router
from app.api.routes_networks import router as networks_router
from app.api.deps import get_current_user, require_role
from app.models.enums import UserRole
from app.models.user import User

app = FastAPI(
    title="SmartNRW API",
    description="AI-Enabled Smart Non-Revenue Water Management System — PRJ_318",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(zones_router)
app.include_router(readings_router)
app.include_router(nrw_router)
app.include_router(ai_router)
app.include_router(data_sources_router)
app.include_router(alerts_router)
app.include_router(maintenance_router)
app.include_router(worker_router)
app.include_router(devices_router)
app.include_router(hardware_router)
app.include_router(hydraulics_router)
app.include_router(live_router)
app.include_router(networks_router)


@app.get("/")
async def root():
    return {"service": "SmartNRW API", "status": "running", "version": "0.1.0"}


@app.get("/health")
async def health():
    """Liveness check — no dependencies."""
    return {"status": "ok"}


@app.get("/health/db")
async def health_db(db: AsyncSession = Depends(get_db)):
    """Readiness check — confirms Postgres connectivity."""
    result = await db.execute(text("SELECT 1"))
    value = result.scalar()
    return {"status": "ok" if value == 1 else "degraded", "database": "postgres"}


@app.get("/health/full")
async def health_full(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Aggregate readiness check for the V8 System Health dashboard page.
    Checks each dependency independently and never lets one failure hide
    another — a database outage shouldn't produce a response that looks
    identical to a Redis outage. overall_status is 'ok' only if every
    component reports 'ok'; otherwise 'degraded', never a raised
    exception, since the whole point of this endpoint is to be checkable
    even while other things are broken.

    Requires authentication (any logged-in role) — fixed after an
    external security review correctly identified that this endpoint,
    unlike the minimal /health and /health/db liveness/readiness probes
    above, returns genuinely sensitive operational detail: raw exception
    strings from failed dependency checks, and the AI model artifact's
    filesystem path. An unauthenticated caller on the public internet has
    no legitimate need for that detail; the dashboard already sends a
    bearer token for this call (lib/api.ts:health()), so gating it here
    breaks nothing that was actually working. /health and /health/db stay
    unauthenticated deliberately — container orchestration liveness/
    readiness probes (Docker healthcheck, a future k8s deployment) cannot
    supply a JWT, and neither endpoint leaks anything beyond a bare
    ok/degraded status.
    """
    components: dict[str, dict] = {}

    try:
        result = await db.execute(text("SELECT 1"))
        components["database"] = {"status": "ok" if result.scalar() == 1 else "degraded"}
    except Exception as e:
        components["database"] = {"status": "down", "detail": str(e)}

    try:
        from app.core.rate_limit import get_redis
        r = get_redis()
        pong = await r.ping()
        components["redis"] = {"status": "ok" if pong else "degraded"}
    except Exception as e:
        components["redis"] = {"status": "down", "detail": str(e)}

    try:
        from app.core.rate_limit import get_redis
        from app.workers.worker import WORKER_HEARTBEAT_KEY
        r = get_redis()
        last_heartbeat = await r.get(WORKER_HEARTBEAT_KEY)
        components["worker"] = (
            {"status": "ok", "last_heartbeat": last_heartbeat}
            if last_heartbeat
            else {"status": "down", "detail": "No worker heartbeat within the last cycle — check the worker container."}
        )
    except Exception as e:
        components["worker"] = {"status": "down", "detail": str(e)}

    model_exists = os.path.isfile(settings.MODEL_PATH)
    components["ai_model"] = (
        {"status": "ok", "path": settings.MODEL_PATH}
        if model_exists
        else {"status": "down", "detail": f"Model artifact not found at {settings.MODEL_PATH}"}
    )

    components["api"] = {"status": "ok"}

    overall = "ok" if all(c["status"] == "ok" for c in components.values()) else "degraded"
    return {
        "status": overall,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "components": components,
    }


@app.get("/admin/ping")
async def admin_ping(current_user: User = Depends(require_role([UserRole.ADMIN]))):
    """
    Admin-only smoke-test route. Exists to prove RBAC actually rejects
    non-admins, not just that a token is valid. Remove or repurpose once
    Phase 4+ adds real admin-only endpoints (zone/sensor management).
    """
    return {"message": f"pong, admin {current_user.email}"}
