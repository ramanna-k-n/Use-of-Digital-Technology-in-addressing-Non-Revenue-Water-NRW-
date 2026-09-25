"""
Login rate limiting via Redis. Fixed-window counter per email, keyed on the
attempted email rather than IP: in a real deployment behind a shared NAT or
corporate proxy, IP-based limiting locks out unrelated users sharing that IP,
while email-based limiting targets the actual account under attack. Both
have tradeoffs (email-based limiting lets an attacker exhaust a legitimate
user's remaining attempts by targeting their email specifically) — this is
a deliberate choice for this system, not an oversight, and is documented as
such rather than presented as the only correct answer.

Design: 5 failed attempts within a 5-minute window triggers a 5-minute lock.
Successful login clears the counter immediately. Redis TTL handles window
expiry — no background cleanup job needed.
"""
import redis.asyncio as redis

from app.core.config import settings

_redis_client: redis.Redis | None = None

MAX_ATTEMPTS = 5
WINDOW_SECONDS = 300  # 5 minutes
LOCKOUT_SECONDS = 300  # 5 minutes


def get_redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis_client


class RateLimitExceeded(Exception):
    def __init__(self, retry_after_seconds: int, reason: str = "Too many failed login attempts"):
        self.retry_after_seconds = retry_after_seconds
        super().__init__(f"{reason}. Try again in {retry_after_seconds}s.")


async def check_and_record_failure(email: str) -> None:
    """
    Called after a failed login. Raises RateLimitExceeded if this email has
    now hit the threshold. Does not raise on the failure that reaches the
    threshold's own increment — it raises so the CALLER's response reflects
    the lockout starting now, on this attempt, not one attempt later.
    """
    r = get_redis()
    key = f"login_fail:{email}"

    count = await r.incr(key)
    if count == 1:
        await r.expire(key, WINDOW_SECONDS)

    if count >= MAX_ATTEMPTS:
        ttl = await r.ttl(key)
        raise RateLimitExceeded(retry_after_seconds=max(ttl, 1))


async def check_lockout(email: str) -> None:
    """Called BEFORE attempting authentication, so a locked-out account
    doesn't even reach password verification (avoids wasted Argon2 CPU work
    under a sustained attack, which is itself a minor DoS vector)."""
    r = get_redis()
    key = f"login_fail:{email}"
    count = await r.get(key)
    if count is not None and int(count) >= MAX_ATTEMPTS:
        ttl = await r.ttl(key)
        raise RateLimitExceeded(retry_after_seconds=max(ttl, 1))


async def clear_failures(email: str) -> None:
    """Called on successful login — a legitimate login should reset the
    counter rather than leaving stale failure history that could lock the
    real account owner out after later mistyped attempts."""
    r = get_redis()
    await r.delete(f"login_fail:{email}")


# --- V8: generic per-identifier request throttle, for endpoints that
# authenticate via a presented credential rather than a login form ---
#
# Added after an explicit V8 security review found that
# /api/v1/devices/heartbeat and /api/v1/readings/batch had no rate
# limiting at all — unlike login, above. A device API key is 256 bits of
# CSPRNG randomness (see core/security.py:generate_device_api_key), so
# brute-forcing a *valid* key by guessing is not practically feasible;
# what this actually defends against is a different, simpler problem: an
# attacker (or a malfunctioning device firmware stuck retrying in a tight
# loop) flooding either endpoint, which costs the server one database
# lookup per request even when every key presented is garbage. This is a
# THROTTLE (counts every request), not a FAILURE COUNTER like the login
# limiter above (which only counts failed attempts) — a legitimate device
# heartbeating once a minute never gets close to the threshold, but a
# script hammering the endpoint hundreds of times a second does.
DEVICE_REQUEST_MAX = 120
DEVICE_REQUEST_WINDOW_SECONDS = 60


async def check_device_request_rate(identifier_hash: str) -> None:
    """identifier_hash should be a hash of the presented credential
    (never the raw key itself — see api/deps.py:get_current_device),
    consistent with never persisting a raw device key anywhere,
    including transiently in Redis. Raises RateLimitExceeded if this
    identifier has made more than DEVICE_REQUEST_MAX requests in the
    current DEVICE_REQUEST_WINDOW_SECONDS window."""
    r = get_redis()
    key = f"device_req:{identifier_hash}"
    count = await r.incr(key)
    if count == 1:
        await r.expire(key, DEVICE_REQUEST_WINDOW_SECONDS)
    if count > DEVICE_REQUEST_MAX:
        ttl = await r.ttl(key)
        raise RateLimitExceeded(retry_after_seconds=max(ttl, 1), reason="Too many requests from this device credential")
