"""
Phase 2 Auth & Multi-User RBAC test suite.

Verifies:
- Self-registration with PENDING approval lifecycle
- Admin user management (status approval, suspension, role assignment)
- Password reset lifecycle (forgot-password, token verification, password update)
- Operator role authorization boundaries
- Resource-level zone authorization (restricted zone vs global admin)
- Token revocation and logout with Redis blacklist
- HttpOnly cookie-based session authentication
"""
import uuid
import pytest
from tests.conftest import ADMIN_EMAIL, ADMIN_PASSWORD


@pytest.mark.asyncio
async def test_self_signup_requires_admin_approval(client, admin_headers, fresh_zone_id):
    """New users registering via self-signup start as PENDING and cannot log in until approved."""
    signup_payload = {
        "email": "operator1@utility.example.org",
        "password": "StrongPassword123!",
        "full_name": "Field Operator One",
        "organization": "Bangalore Water Supply Board",
        "requested_role": "operator",
    }
    # 1. Signup
    signup_res = await client.post("/auth/signup", json=signup_payload)
    assert signup_res.status_code == 201
    user_data = signup_res.json()
    assert user_data["status"] == "pending"
    assert user_data["is_active"] is False
    assert user_data["role"] == "operator"
    assert user_data["organization"] == "Bangalore Water Supply Board"
    user_id = user_data["id"]

    # 2. Try to log in immediately - must be blocked with 403 pending approval
    login_res = await client.post("/auth/login", json={
        "email": "operator1@utility.example.org",
        "password": "StrongPassword123!",
    })
    assert login_res.status_code == 403
    assert "pending administrator approval" in login_res.json()["detail"].lower()

    # 3. Admin approves account
    approve_res = await client.put(
        f"/admin/users/{user_id}/status",
        json={"status": "active"},
        headers=admin_headers,
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "active"
    assert approve_res.json()["is_active"] is True

    # 4. Now user can log in successfully
    active_login = await client.post("/auth/login", json={
        "email": "operator1@utility.example.org",
        "password": "StrongPassword123!",
    })
    assert active_login.status_code == 200
    assert "access_token" in active_login.json()


@pytest.mark.asyncio
async def test_admin_user_management_lifecycle(client, admin_headers, fresh_zone_id):
    """Admin can list users, update status to suspended, change roles, and assign zones."""
    # Create an active engineer via admin registration
    email = f"eng_{uuid.uuid4().hex[:6]}@utility.example.org"
    reg_res = await client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Test Engineer",
            "role": "engineer",
            "organization": "Zone West Ops",
        },
        headers=admin_headers,
    )
    assert reg_res.status_code == 201
    user_id = reg_res.json()["id"]

    # List users with filter
    list_res = await client.get("/admin/users?role=engineer", headers=admin_headers)
    assert list_res.status_code == 200
    assert any(u["id"] == user_id for u in list_res.json())

    # Suspend user
    suspend_res = await client.put(
        f"/admin/users/{user_id}/status",
        json={"status": "suspended"},
        headers=admin_headers,
    )
    assert suspend_res.status_code == 200
    assert suspend_res.json()["status"] == "suspended"
    assert suspend_res.json()["is_active"] is False

    # Suspended user login attempt is blocked
    login_attempt = await client.post("/auth/login", json={
        "email": email,
        "password": "Password123!",
    })
    assert login_attempt.status_code == 403
    assert "suspended" in login_attempt.json()["detail"].lower()

    # Assign zone to user
    assign_zone_res = await client.put(
        f"/admin/users/{user_id}/assign-zone",
        json={"assigned_zone_id": fresh_zone_id},
        headers=admin_headers,
    )
    assert assign_zone_res.status_code == 200
    assert assign_zone_res.json()["assigned_zone_id"] == fresh_zone_id


@pytest.mark.asyncio
async def test_forgot_and_reset_password_flow(client, admin_headers):
    """Verifies complete forgot-password and reset-password token verification flow."""
    email = f"user_{uuid.uuid4().hex[:6]}@utility.example.org"
    reg_res = await client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "OriginalPassword123!",
            "full_name": "Reset Test User",
            "role": "operator",
        },
        headers=admin_headers,
    )
    assert reg_res.status_code == 201

    # 1. Request forgot password
    forgot_res = await client.post("/auth/forgot-password", json={"email": email})
    assert forgot_res.status_code == 200
    token = forgot_res.json().get("reset_token")
    assert token is not None

    # 2. Reset password with bad token fails
    bad_reset = await client.post("/auth/reset-password", json={
        "token": "invalid-token-12345",
        "new_password": "NewSecretPassword123!",
    })
    assert bad_reset.status_code == 400

    # 3. Reset password with valid token succeeds
    good_reset = await client.post("/auth/reset-password", json={
        "token": token,
        "new_password": "NewSecretPassword123!",
    })
    assert good_reset.status_code == 200

    # 4. Old password no longer works
    old_login = await client.post("/auth/login", json={
        "email": email,
        "password": "OriginalPassword123!",
    })
    assert old_login.status_code == 401

    # 5. New password works
    new_login = await client.post("/auth/login", json={
        "email": email,
        "password": "NewSecretPassword123!",
    })
    assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_operator_role_permissions(client, admin_headers, fresh_zone_id):
    """Operator can manage alerts and maintenance tasks, but cannot register devices/sensors."""
    email = f"op_{uuid.uuid4().hex[:6]}@utility.example.org"
    await client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "OperatorPass123!",
            "full_name": "Test Operator",
            "role": "operator",
        },
        headers=admin_headers,
    )
    op_login = await client.post("/auth/login", json={"email": email, "password": "OperatorPass123!"})
    op_token = op_login.json()["access_token"]
    op_headers = {"Authorization": f"Bearer {op_token}"}

    # Operator CAN create maintenance task
    maint_res = await client.post(
        "/maintenance",
        json={
            "zone_id": fresh_zone_id,
            "description": "Routine valve inspection by operator",
            "assigned_to": "Field Crew A",
        },
        headers=op_headers,
    )
    assert maint_res.status_code == 201

    # Operator CANNOT register a device (admin only)
    dev_res = await client.post(
        "/api/v1/devices/register",
        json={
            "device_id": f"DEV-OP-{uuid.uuid4().hex[:4]}",
            "name": "Operator Gateway",
            "zone_id": fresh_zone_id,
        },
        headers=op_headers,
    )
    assert dev_res.status_code == 403


@pytest.mark.asyncio
async def test_resource_level_zone_authorization(client, admin_headers, fresh_zone_id):
    """User assigned to Zone A cannot access Zone B resources."""
    # Create second zone
    z2_res = await client.post(
        "/zones",
        json={"name": "Restricted Zone 2", "code": f"RZ2-{uuid.uuid4().hex[:4]}", "description": "Other zone"},
        headers=admin_headers,
    )
    assert z2_res.status_code == 201
    zone2_id = z2_res.json()["id"]

    # Create operator assigned strictly to fresh_zone_id
    email = f"zone_op_{uuid.uuid4().hex[:6]}@utility.example.org"
    await client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Zone Restricted Operator",
            "role": "operator",
            "assigned_zone_id": fresh_zone_id,
        },
        headers=admin_headers,
    )
    login_res = await client.post("/auth/login", json={"email": email, "password": "Password123!"})
    op_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Can access own zone
    own_access = await client.get(f"/alerts/{fresh_zone_id}", headers=op_headers)
    assert own_access.status_code == 200

    # CANNOT access other zone (403 Forbidden)
    other_access = await client.get(f"/alerts/{zone2_id}", headers=op_headers)
    assert other_access.status_code == 403
    assert "restricted to assigned zone" in other_access.json()["detail"].lower()


@pytest.mark.asyncio
async def test_token_revocation_on_logout(client, admin_headers):
    """Logging out revokes the JWT token via Redis blacklist so it can no longer be used."""
    email = f"logout_{uuid.uuid4().hex[:6]}@utility.example.org"
    await client.post(
        "/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Logout User", "role": "viewer"},
        headers=admin_headers,
    )
    login_res = await client.post("/auth/login", json={"email": email, "password": "Password123!"})
    token = login_res.json()["access_token"]
    user_headers = {"Authorization": f"Bearer {token}"}

    # User can access /auth/me before logout
    me_before = await client.get("/auth/me", headers=user_headers)
    assert me_before.status_code == 200

    # Logout
    logout_res = await client.post("/auth/logout", headers=user_headers)
    assert logout_res.status_code == 200

    # Using the same token now returns 401 Unauthorized
    me_after = await client.get("/auth/me", headers=user_headers)
    assert me_after.status_code == 401
    assert "revoked" in me_after.json()["detail"].lower()


@pytest.mark.asyncio
async def test_httponly_cookie_authentication(client, admin_headers):
    """Web browsers requesting cookie authentication receive HttpOnly cookie and can authenticate with it."""
    email = f"cookie_{uuid.uuid4().hex[:6]}@utility.example.org"
    await client.post(
        "/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Cookie User", "role": "viewer"},
        headers=admin_headers,
    )

    # Login requesting cookie
    login_res = await client.post("/auth/login?cookie=true", json={"email": email, "password": "Password123!"})
    assert login_res.status_code == 200
    assert "access_token" in login_res.cookies

    # Now call /auth/me without Authorization header; client automatically presents the cookie
    cookie_res = await client.get("/auth/me")
    assert cookie_res.status_code == 200
    assert cookie_res.json()["email"] == email


@pytest.mark.asyncio
async def test_signup_cannot_request_admin_role(client):
    """Public /auth/signup must reject requested_role=admin at the schema
    level (422), not merely omit admin from a frontend dropdown. Regression
    test for a real gap: a direct POST could previously request admin and
    land as a PENDING account an approving admin might not scrutinize."""
    email = f"escalate_{uuid.uuid4().hex[:6]}@utility.example.org"
    r = await client.post(
        "/auth/signup",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Attempted Escalation",
            "requested_role": "admin",
        },
    )
    assert r.status_code == 422
    assert "admin" in r.text.lower()


@pytest.mark.asyncio
async def test_signup_still_accepts_non_admin_roles(client, admin_headers):
    """Sanity check alongside the rejection test above — make sure fixing
    the admin case didn't accidentally break the legitimate roles."""
    email = f"legit_{uuid.uuid4().hex[:6]}@utility.example.org"
    r = await client.post(
        "/auth/signup",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Legit Operator",
            "requested_role": "operator",
        },
    )
    assert r.status_code in (200, 201)


@pytest.mark.asyncio
async def test_zone_restricted_user_cannot_read_other_zone_nrw_ai_sensors_devices(
    client, admin_headers, fresh_zone_id
):
    """Regression test for the zone-authorization gap found in routes_nrw.py,
    routes_ai.py, routes_zones.py (sensors), and routes_devices.py — all four
    previously let ANY authenticated user read ANY zone's data regardless of
    assigned_zone_id. Covers all four in one flow since they share the same
    restricted-operator setup."""
    z2_res = await client.post(
        "/zones",
        json={"name": "NRW/AI Isolation Zone", "code": f"NAI-{uuid.uuid4().hex[:4]}", "description": "other zone"},
        headers=admin_headers,
    )
    assert z2_res.status_code == 201
    zone2_id = z2_res.json()["id"]

    email = f"nai_op_{uuid.uuid4().hex[:6]}@utility.example.org"
    await client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "NAI Restricted Operator",
            "role": "operator",
            "assigned_zone_id": fresh_zone_id,
        },
        headers=admin_headers,
    )
    login_res = await client.post("/auth/login", json={"email": email, "password": "Password123!"})
    op_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # NRW: own zone OK, other zone 403
    assert (await client.get(f"/nrw/{fresh_zone_id}", headers=op_headers)).status_code == 200
    nrw_other = await client.get(f"/nrw/{zone2_id}", headers=op_headers)
    assert nrw_other.status_code == 403

    # AI predictions: own zone OK, other zone 403
    assert (await client.get(f"/ai/predictions/{fresh_zone_id}", headers=op_headers)).status_code == 200
    ai_other = await client.get(f"/ai/predictions/{zone2_id}", headers=op_headers)
    assert ai_other.status_code == 403

    # Sensors: own zone OK, other zone 403
    assert (await client.get(f"/zones/{fresh_zone_id}/sensors", headers=op_headers)).status_code == 200
    sensors_other = await client.get(f"/zones/{zone2_id}/sensors", headers=op_headers)
    assert sensors_other.status_code == 403

    # Devices: register one device in each zone as admin, then confirm the
    # restricted operator's list only contains their own zone's device, and
    # direct-by-id lookup of the other zone's device is 403.
    dev1 = await client.post(
        "/api/v1/devices/register",
        json={"device_id": f"GW-NAI-OWN-{uuid.uuid4().hex[:6]}", "name": "Own Zone Gateway", "zone_id": fresh_zone_id},
        headers=admin_headers,
    )
    assert dev1.status_code == 201
    dev2 = await client.post(
        "/api/v1/devices/register",
        json={"device_id": f"GW-NAI-OTHER-{uuid.uuid4().hex[:6]}", "name": "Other Zone Gateway", "zone_id": zone2_id},
        headers=admin_headers,
    )
    assert dev2.status_code == 201
    other_device_id = dev2.json()["device_id"]

    list_res = await client.get("/api/v1/devices", headers=op_headers)
    assert list_res.status_code == 200
    listed_ids = {d["device_id"] for d in list_res.json()}
    assert dev1.json()["device_id"] in listed_ids
    assert other_device_id not in listed_ids

    direct_res = await client.get(f"/api/v1/devices/{other_device_id}", headers=op_headers)
    assert direct_res.status_code == 403

    # Admin is unaffected by any of the above — sanity check the fix didn't
    # accidentally scope admins too.
    admin_list = await client.get("/api/v1/devices", headers=admin_headers)
    assert admin_list.status_code == 200
    assert other_device_id in {d["device_id"] for d in admin_list.json()}
