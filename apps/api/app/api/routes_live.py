"""Authenticated, zone-scoped live event stream."""
import asyncio
import uuid

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.events import event_channel
from app.core.rate_limit import get_redis
from app.core.security import decode_access_token, is_token_revoked
from app.db.session import AsyncSessionLocal
from app.models.enums import UserStatus
from app.services.auth_service import get_user_by_id
from app.api.deps import check_user_zone_access

router = APIRouter(tags=["live"])


@router.websocket("/ws/live")
async def live_events(websocket: WebSocket, zone_id: uuid.UUID, token: str | None = Query(default=None)):
    raw_token = token or websocket.cookies.get("access_token")
    if not raw_token:
        await websocket.close(code=1008)
        return

    payload = decode_access_token(raw_token)
    if payload is None or await is_token_revoked(payload):
        await websocket.close(code=1008)
        return

    try:
        user_id = uuid.UUID(payload["sub"])
    except (KeyError, ValueError):
        await websocket.close(code=1008)
        return

    async with AsyncSessionLocal() as db:
        user = await get_user_by_id(db, user_id)

    if user is None or user.status != UserStatus.ACTIVE or not user.is_active:
        await websocket.close(code=1008)
        return

    try:
        check_user_zone_access(user, zone_id)
    except Exception:
        await websocket.close(code=1008)
        return

    redis = get_redis()
    pubsub = redis.pubsub()
    await pubsub.subscribe(event_channel(zone_id))
    await websocket.accept()
    await websocket.send_json({"event": "LIVE_CONNECTED", "zone_id": str(zone_id), "data": {}})

    try:
        while True:
            pubsub_task = asyncio.create_task(
                pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            )
            receive_task = asyncio.create_task(websocket.receive_text())
            done, pending = await asyncio.wait(
                {pubsub_task, receive_task},
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()

            if pubsub_task in done:
                message = pubsub_task.result()
                if message and message.get("type") == "message":
                    await websocket.send_text(message["data"])
            if receive_task in done:
                receive_task.result()
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(event_channel(zone_id))
        await pubsub.aclose()