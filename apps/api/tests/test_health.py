"""
Tests for the health-check endpoints — specifically that /health/full's
authentication requirement (added after an external security review
correctly identified it was publicly exposing exception detail and the
AI model's filesystem path) is actually enforced, and that the minimal
/health and /health/db liveness/readiness probes remain deliberately
unauthenticated for container-orchestration compatibility.
"""


async def test_health_is_public(client):
    """Liveness probe — no dependencies, no auth. A Docker healthcheck or
    future k8s liveness probe cannot supply a JWT."""
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_health_db_is_public(client):
    """Readiness probe — checks Postgres connectivity, still no auth
    required, and does not leak exception detail the way /health/full
    intentionally does for authenticated diagnostic purposes."""
    r = await client.get("/health/db")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


async def test_health_full_requires_authentication(client):
    """The actual fix under test: an unauthenticated caller must be
    rejected, not shown database/redis/worker/model-path detail."""
    r = await client.get("/health/full")
    assert r.status_code == 401


async def test_health_full_works_for_authenticated_user(client, admin_headers):
    """The dashboard's System Health page (lib/api.ts:health()) already
    sends a bearer token — confirms gating the endpoint didn't break the
    one caller that actually needs it."""
    r = await client.get("/health/full", headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["status"] in ("ok", "degraded")
    assert set(body["components"].keys()) == {"database", "redis", "worker", "ai_model", "api"}
