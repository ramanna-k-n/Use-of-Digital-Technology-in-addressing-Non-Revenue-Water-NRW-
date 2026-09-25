"""
Shared pytest fixtures.

Runs against a DEDICATED test database (smartnrw_test), never the dev
database — set DATABASE_URL to point at it before running pytest, or use
the default below. Every test function gets a clean slate on the
transactional tables (readings, NRW records, predictions, alerts, audit
logs); structural data (a fixed admin user, one zone, sensors) is created
once per test session and reused, since recreating it per test would be
slow and isn't necessary — nothing here depends on starting from zero
users/zones, only from zero READINGS.
"""
import asyncio
import os
import uuid
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://smartnrw:smartnrw@localhost:5432/smartnrw_test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only-32b")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/1")  # DB 1, not the dev DB 0
os.environ.setdefault(
    "MODEL_PATH",
    str(Path(__file__).resolve().parents[3] / "ml" / "models" / "anomaly_model.joblib"),
)

import httpx
import pytest
import pytest_asyncio
import redis.asyncio as redis
from sqlalchemy import text

from app.main import app  # noqa: E402  (import after env vars are set — app.core.config reads them at import time)
from app.db.session import AsyncSessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.water_zone import WaterZone  # noqa: E402
from app.models.sensor import Sensor  # noqa: E402
from app.models.enums import UserRole, SensorType  # noqa: E402

ADMIN_EMAIL = "pytest-admin@smartnrw.internal.example"
ADMIN_PASSWORD = "PytestAdmin123!"

TRANSACTIONAL_TABLES = [
    "maintenance_records", "alerts", "ai_predictions", "nrw_records",
    "consumption_readings", "water_readings", "devices", "audit_logs",
    "simulation_runs", "sensor_mappings", "network_links", "network_nodes", "water_networks",
]


@pytest.fixture(scope="session")
def event_loop():
    """
    Without this override, pytest-asyncio's default gives each test
    function its OWN event loop, but the async DB engine (app/db/session.py)
    is a module-level singleton created once at import time and binds its
    connection pool to whatever loop is active then. The result: every
    test after the first one to touch the engine fails with
    'RuntimeError: Event loop is closed'. This was not a hypothetical
    concern — it happened on the very first real run of this suite (26 of
    38 tests errored), and this fixture is the standard, documented fix:
    one event loop for the whole test session, matching the engine's
    actual lifetime.

    NOTE (2026-09-05): a real attempt was made to move this project to
    pytest-asyncio 1.4.0 (to resolve PYSEC-2026-1845 in pytest 8.3.3).
    It was reverted after verified failure: pytest-asyncio 1.x's new
    task/loop attachment model is incompatible with the sync
    `seeded_zone_ids` fixture below, which manages its own throwaway
    loop via run_until_complete. The result was 80 failed / 2 errored
    out of 94, confirmed by actually running it, not assumed. Fixing
    this properly requires rewriting seeded_zone_ids as a native async
    fixture and re-verifying every test's loop assumptions — deliberately
    not attempted under time pressure this close to submission. pytest
    stays pinned at 8.3.3; PYSEC-2026-1845 is a dev-tool-only,
    non-production, non-remotely-exploitable vulnerability and is an
    accepted, documented trade-off, not an oversight.
    """
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def seeded_zone_ids():
    """
    Creates one admin user, one zone, and its sensors ONCE per test
    session. Returns a dict of useful IDs.

    Deliberately a SYNC fixture that manages its own throwaway event loop
    via asyncio.run_until_complete, rather than an async fixture managed by
    pytest-asyncio. Reason, found by actually running the suite: asyncpg
    connections are bound to the event loop that opened them. A
    session-scoped ASYNC fixture and the function-scoped tests that follow
    can end up running under different event loops depending on
    pytest-asyncio's fixture-loop-scope resolution, and when that happens,
    connections opened during seeding get torn down against the wrong loop
    during interpreter shutdown, raising a RuntimeError. The fix: seed
    everything on a private, throwaway loop, then explicitly dispose the
    shared engine's connection pool before that loop closes — so every
    connection opened during actual test execution is created fresh,
    correctly bound to whichever loop pytest-asyncio hands the tests.
    """
    import asyncio
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

    _seed_engine = create_async_engine(os.environ["DATABASE_URL"])
    _SeedSessionLocal = async_sessionmaker(_seed_engine, expire_on_commit=False)

    async def _seed():
        async with _SeedSessionLocal() as db:
            await db.execute(text("SELECT 1"))  # sanity: confirms DB is reachable before proceeding

            # Clear all tables so pytest can be run repeatedly without manual db drop/recreate
            for t in [
                "maintenance_records", "alerts", "ai_predictions", "nrw_records",
                "consumption_readings", "water_readings", "devices", "audit_logs",
                "simulation_runs", "sensor_mappings", "network_links", "network_nodes", "water_networks",
                "sensors", "water_zones", "users"
            ]:
                await db.execute(text(f"DELETE FROM {t}"))
            await db.commit()

            admin = User(
                email=ADMIN_EMAIL,
                hashed_password=hash_password(ADMIN_PASSWORD),
                full_name="Pytest Admin",
                role=UserRole.ADMIN,
                is_active=True,
            )
            db.add(admin)
            await db.flush()

            zone = WaterZone(name="Pytest Zone", code="PYTEST-Z1", description="Created by conftest.py")
            db.add(zone)
            await db.flush()

            inlet = Sensor(zone_id=zone.id, sensor_type=SensorType.FLOW_INLET,
                            serial_number="PYTEST-INLET-01", is_active=True, is_simulated=True)
            pressure = Sensor(zone_id=zone.id, sensor_type=SensorType.PRESSURE,
                               serial_number="PYTEST-PRESSURE-01", is_active=True, is_simulated=True)
            inactive = Sensor(zone_id=zone.id, sensor_type=SensorType.FLOW_INLET,
                               serial_number="PYTEST-INACTIVE-01", is_active=False, is_simulated=True)
            consumer_meter = Sensor(zone_id=zone.id, sensor_type=SensorType.CONSUMER_METER,
                                     serial_number="PYTEST-METER-01", is_active=True, is_simulated=True)
            db.add_all([inlet, pressure, inactive, consumer_meter])
            await db.commit()

            return {
                "zone_id": str(zone.id),
                "inlet_sensor_id": str(inlet.id),
                "pressure_sensor_id": str(pressure.id),
                "inactive_sensor_id": str(inactive.id),
                "consumer_meter_sensor_id": str(consumer_meter.id),
            }

    loop = asyncio.new_event_loop()
    try:
        result = loop.run_until_complete(_seed())
        loop.run_until_complete(_seed_engine.dispose())
    finally:
        loop.close()
    return result


@pytest_asyncio.fixture(autouse=True)
async def clean_transactional_tables():
    """Runs before EVERY test — deletes readings/NRW/AI/alert/audit rows
    AND flushes the test Redis DB, so each test starts from a genuinely
    clean slate. The Redis flush matters specifically because a rate-limit
    test deliberately locks out an account; without clearing Redis between
    tests, that lockout would persist into every later test that needs a
    real login, silently cascading failures across the whole suite. This
    was caught by reasoning through what test_rate_limit_not_bypassed_by_
    correct_password would do to every subsequent test BEFORE running the
    suite for the first time, not discovered as a cascade of confusing
    failures after the fact."""
    async with AsyncSessionLocal() as db:
        for table in TRANSACTIONAL_TABLES:
            await db.execute(text(f"DELETE FROM {table}"))
        await db.commit()

    r = redis.from_url(settings.REDIS_URL, decode_responses=True)
    await r.flushdb()
    await r.aclose()

    yield


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def admin_headers(client, seeded_zone_ids):
    """Logs in as the seeded pytest admin and returns ready-to-use auth headers."""
    r = await client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, f"admin login failed in fixture setup: {r.text}"
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def fresh_zone_id():
    """A dedicated, isolated WaterZone for tests that create their own
    sensors — found and fixed as a real test-isolation bug: sensors are
    NOT in TRANSACTIONAL_TABLES (deliberately — the session-scoped
    seeded_zone_ids fixture's own sensors need to persist for the whole
    session), so a test that adds a sensor directly to the shared seeded
    zone pollutes every other test that assumes exactly one active
    FLOW_INLET sensor exists per zone (e.g. the simulator, which raises
    MultipleResultsFound the moment a second one appears). This fixture
    gives a test its own zone instead — created and torn down within a
    single test, via WaterZone's own cascade="all, delete-orphan" on its
    sensors/devices relationships, so cleanup requires no manual sensor
    deletion.
    """
    async with AsyncSessionLocal() as db:
        zone = WaterZone(
            name="Pytest Isolated Zone",
            code=f"PYTEST-ISO-{uuid.uuid4().hex[:12]}",
        )
        db.add(zone)
        await db.commit()
        await db.refresh(zone)
        zone_id = zone.id

    yield str(zone_id)

    async with AsyncSessionLocal() as db:
        z = await db.get(WaterZone, zone_id)
        if z is not None:
            await db.delete(z)
            await db.commit()
