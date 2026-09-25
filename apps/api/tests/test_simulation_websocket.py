import asyncio
import os
import socket
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
import websockets
from sqlalchemy import select

from app.core.events import event_channel, publish_zone_event
from app.core.security import create_access_token, hash_password
from app.db.session import AsyncSessionLocal
from app.models.enums import UserRole, UserStatus
from app.models.user import User
from app.models.water_zone import WaterZone


async def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


async def _wait_for_server(url: str, process: subprocess.Popen) -> None:
    import httpx

    for _ in range(50):
        if process.poll() is not None:
            raise AssertionError("Uvicorn exited before becoming ready")
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url)
                if response.status_code == 200:
                    return
        except httpx.HTTPError:
            pass
        await asyncio.sleep(0.1)
    raise AssertionError("Uvicorn did not become ready")


@pytest.mark.asyncio
async def test_authenticated_websocket_receives_post_commit_events_and_enforces_zone_access(seeded_zone_ids):
    zone_id = uuid.UUID(seeded_zone_ids["zone_id"])
    async with AsyncSessionLocal() as db:
        restricted_zone = WaterZone(name="WebSocket restricted zone", code=f"WS-{uuid.uuid4().hex[:10]}")
        db.add(restricted_zone)
        await db.flush()
        restricted_user = User(
            email=f"ws-restricted-{uuid.uuid4().hex[:8]}@smartnrw.internal.example",
            hashed_password=hash_password("WebSocketPass123!"),
            full_name="WebSocket Restricted User",
            role=UserRole.ENGINEER,
            status=UserStatus.ACTIVE,
            is_active=True,
            assigned_zone_id=zone_id,
        )
        db.add(restricted_user)
        await db.commit()
        await db.refresh(restricted_user)
        restricted_token = create_access_token(str(restricted_user.id), restricted_user.role.value)

    admin_id = None
    async with AsyncSessionLocal() as db:
        admin_id = await db.scalar(select(User.id).where(User.email == "pytest-admin@smartnrw.internal.example"))
    admin_token = create_access_token(str(admin_id), UserRole.ADMIN.value)

    port = await _free_port()
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
    environment["DATABASE_URL"] = os.environ["DATABASE_URL"]
    environment["REDIS_URL"] = os.environ["REDIS_URL"]
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        await _wait_for_server(f"http://127.0.0.1:{port}/health", process)
        ws_url = f"ws://127.0.0.1:{port}/ws/live?zone_id={zone_id}&token={admin_token}"
        async with websockets.connect(ws_url) as websocket:
            connected = await asyncio.wait_for(websocket.recv(), timeout=2)
            assert __import__("json").loads(connected)["event"] == "LIVE_CONNECTED"

            for event_name in ("SIMULATION_UPDATED", "READING_UPDATED", "ALERT_CREATED"):
                await publish_zone_event(event_name, zone_id, {"network_id": "E2E", "entity_id": "PIPE-E2E"})
                event = __import__("json").loads(await asyncio.wait_for(websocket.recv(), timeout=2))
                assert event["event"] == event_name
                assert event["zone_id"] == str(zone_id)
                assert "timestamp" in event

        forbidden_url = f"ws://127.0.0.1:{port}/ws/live?zone_id={restricted_zone.id}&token={restricted_token}"
        with pytest.raises(websockets.exceptions.InvalidStatus) as error:
            async with websockets.connect(forbidden_url) as websocket:
                await websocket.recv()
        assert error.value.response.status_code == 403
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
