"""Best-effort Redis events for live dashboard subscribers."""
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.rate_limit import get_redis

EVENT_CHANNEL_PREFIX = "smartnrw:events:zone:"


def event_channel(zone_id: uuid.UUID | str) -> str:
    return f"{EVENT_CHANNEL_PREFIX}{zone_id}"


async def publish_zone_event(event_type: str, zone_id: uuid.UUID | str, data: dict[str, Any]) -> None:
    payload = {
        "event": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "zone_id": str(zone_id),
        "data": data,
    }
    await get_redis().publish(event_channel(zone_id), json.dumps(payload, default=str))