"""
Password hashing and JWT utilities.

Design decisions worth defending in a review:
- Argon2 (via passlib), not bcrypt — Argon2id is the current OWASP
  recommendation for password hashing; bcrypt is still acceptable but Argon2
  is the stronger default in 2026.
- JWTs carry only the user's ID (not email) and role, never PII beyond
  what's needed for authorization checks — minimizes exposure if a token
  leaks into logs, and avoids putting a human-meaningful identifier (email)
  in a token that outlives the request that issued it.
- Expiry is enforced by the library (PyJWT) at decode time, not by
  manual timestamp comparison — fewer places to get the logic wrong.
  (Migrated from python-jose on 2026-09-05: python-jose pins
  pyasn1<0.5.0, an abandoned constraint that blocked fixing real,
  scanner-flagged pyasn1/ecdsa CVEs. PyJWT has no required
  dependencies for HS256 and is the actively-maintained standard.)
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from jwt import PyJWTError as JWTError
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def hash_password(plain_password: str) -> str:
    return pwd_context.hash(plain_password)


def create_access_token(subject: str, role: str, expires_minutes: Optional[int] = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    to_encode = {
        "sub": subject,
        "role": role,
        "exp": expire,
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def generate_device_api_key() -> str:
    """32 bytes of CSPRNG randomness, url-safe encoded. Returned to the
    caller exactly once, at device registration — SmartNRW itself only
    ever stores hash_device_api_key(key), never the raw value, the same
    "server can't leak what it doesn't have" property as password
    hashing, applied to a machine credential instead of a human one."""
    return secrets.token_urlsafe(32)


def hash_device_api_key(raw_key: str) -> str:
    """SHA-256, not Argon2 — see models/device.py for why a device
    credential intentionally uses a fast hash rather than a slow one."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def decode_access_token(token: str) -> Optional[dict]:
    """Returns the decoded payload, or None if the token is invalid/expired.
    Caller is responsible for turning None into a 401 — this function never
    raises HTTPException, keeping it usable outside a request context too."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


async def revoke_token(token: str) -> bool:
    """Revokes a JWT token by recording its jti in Redis until the token's exp."""
    payload = decode_access_token(token)
    if not payload:
        return False
    jti = payload.get("jti")
    exp = payload.get("exp")
    if not jti or not exp:
        return False
    from app.core.rate_limit import get_redis
    r = get_redis()
    now = datetime.now(timezone.utc).timestamp()
    ttl = max(int(exp - now), 1)
    await r.set(f"revoked_token:{jti}", "1", ex=ttl)
    return True


async def is_token_revoked(payload: dict) -> bool:
    """Checks whether the decoded token's jti is recorded as revoked in Redis."""
    jti = payload.get("jti")
    if not jti:
        return False
    from app.core.rate_limit import get_redis
    r = get_redis()
    val = await r.get(f"revoked_token:{jti}")
    return val is not None
