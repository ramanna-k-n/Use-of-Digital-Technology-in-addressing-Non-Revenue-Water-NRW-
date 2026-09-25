"""
Authentication and RBAC — the same scenarios verified manually earlier in
this project's development, now automated so they run on every change
instead of requiring someone to remember to re-check them by hand.
"""
import pytest

from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD


async def test_correct_login_succeeds(client, seeded_zone_ids):
    r = await client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert "access_token" in body
    assert body["user"]["email"] == ADMIN_EMAIL
    assert body["user"]["role"] == "admin"


async def test_wrong_password_rejected(client, seeded_zone_ids):
    r = await client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong"})
    assert r.status_code == 401


async def test_nonexistent_email_gives_same_error_as_wrong_password(client, seeded_zone_ids):
    """User-enumeration prevention: the response must not reveal whether
    the account exists."""
    r_wrong_pw = await client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong"})
    r_no_user = await client.post("/auth/login", json={"email": "nobody@smartnrw.internal.example", "password": "wrong"})
    assert r_wrong_pw.status_code == r_no_user.status_code == 401
    assert r_wrong_pw.json()["detail"] == r_no_user.json()["detail"]


async def test_jwt_subject_is_a_uuid_not_email(client, admin_headers):
    """Regression test for a real bug found during development: the JWT
    subject was originally the user's email, contradicting the
    documented design of using the user's ID."""
    import jwt
    token = admin_headers["Authorization"].split(" ")[1]
    decoded = jwt.decode(token, options={"verify_signature": False})
    import uuid
    uuid.UUID(decoded["sub"])  # raises ValueError if not a valid UUID


async def test_me_endpoint_returns_correct_user(client, admin_headers):
    r = await client.get("/auth/me", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["email"] == ADMIN_EMAIL


async def test_garbage_token_rejected_with_401_not_500(client):
    r = await client.get("/auth/me", headers={"Authorization": "Bearer garbage.token.value"})
    assert r.status_code == 401


async def test_missing_token_rejected_on_protected_route(client, seeded_zone_ids):
    r = await client.get("/zones")
    assert r.status_code == 401


async def test_viewer_cannot_write_readings(client, admin_headers, seeded_zone_ids):
    """Register a viewer, confirm they're correctly blocked from write
    operations (403, not 401 — they ARE authenticated, just not
    authorized)."""
    r = await client.post(
        "/auth/register",
        json={"email": "viewer-test@smartnrw.internal.example", "password": "ViewerPass123!",
              "full_name": "Test Viewer", "role": "viewer"},
        headers=admin_headers,
    )
    assert r.status_code == 201

    r_login = await client.post("/auth/login", json={"email": "viewer-test@smartnrw.internal.example", "password": "ViewerPass123!"})
    viewer_headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

    r_write = await client.post(
        "/readings/water",
        json={"sensor_id": seeded_zone_ids["inlet_sensor_id"], "value": 100.0, "unit": "L/min",
              "recorded_at": "2026-01-01T00:00:00Z"},
        headers=viewer_headers,
    )
    assert r_write.status_code == 403  # not 401 — the token IS valid, the role just isn't allowed


async def test_engineer_cannot_register_users(client, admin_headers, seeded_zone_ids):
    r = await client.post(
        "/auth/register",
        json={"email": "engineer-test@smartnrw.internal.example", "password": "EngPass123!",
              "full_name": "Test Engineer", "role": "engineer"},
        headers=admin_headers,
    )
    assert r.status_code == 201

    r_login = await client.post("/auth/login", json={"email": "engineer-test@smartnrw.internal.example", "password": "EngPass123!"})
    engineer_headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

    r_register = await client.post(
        "/auth/register",
        json={"email": "should-fail@smartnrw.internal.example", "password": "Pass1234!", "full_name": "X"},
        headers=engineer_headers,
    )
    assert r_register.status_code == 403


async def test_login_rate_limiting_locks_after_five_failures(client, seeded_zone_ids):
    target_email = "ratelimit-test@smartnrw.internal.example"
    for _ in range(4):
        r = await client.post("/auth/login", json={"email": target_email, "password": "wrong"})
        assert r.status_code == 401
    r5 = await client.post("/auth/login", json={"email": target_email, "password": "wrong"})
    assert r5.status_code == 429
    assert "Retry-After" in r5.headers


async def test_rate_limit_not_bypassed_by_correct_password(client, seeded_zone_ids):
    """The lockout must hold even against the CORRECT password — otherwise
    it's not a real lockout, just a counter that only affects wrong
    guesses."""
    for _ in range(5):
        await client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong"})
    r = await client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 429
