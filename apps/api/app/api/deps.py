"""
Reusable FastAPI dependencies for authentication and authorization.

require_role() returns a NEW dependency function each call — this is
deliberate. FastAPI needs a distinct callable per allowed-role-set so it can
correctly cache/resolve dependencies; sharing one mutable dependency object
across routes with different role requirements is a source of subtle bugs.
"""
import uuid
from typing import Iterable

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token, hash_device_api_key, is_token_revoked
from app.core.rate_limit import check_device_request_rate, RateLimitExceeded
from app.db.session import get_db
from app.models.device import Device
from app.models.user import User
from app.models.enums import UserRole, UserStatus, DeviceStatus
from app.services.auth_service import get_user_by_id

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


async def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # Support Authorization header first, then fallback to HttpOnly access_token cookie
    raw_token = token or request.cookies.get("access_token")
    if not raw_token:
        raise credentials_exception

    payload = decode_access_token(raw_token)
    if payload is None:
        raise credentials_exception

    # Check token revocation blacklist in Redis
    if await is_token_revoked(payload):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
            headers={"WWW-Authenticate": "Bearer"},
        )

    sub: str = payload.get("sub")
    if sub is None:
        raise credentials_exception

    try:
        user_id = uuid.UUID(sub)
    except ValueError:
        # A malformed or pre-migration (email-based) token — treat as
        # invalid rather than letting a UUID parse error surface as a 500.
        raise credentials_exception

    user = await get_user_by_id(db, user_id)
    if user is None:
        raise credentials_exception

    if user.status == UserStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account registration pending administrator approval.",
        )

    if user.status == UserStatus.SUSPENDED or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended or deactivated.",
        )

    return user


async def get_current_device(
    x_device_key: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> Device:
    """Authenticates a hardware gateway via the X-Device-Key header,
    deliberately separate from get_current_user/oauth2_scheme above — a
    device credential is not a user session and must never be usable to
    obtain a JWT or reach any user-only endpoint (see models/device.py).
    A generic 401 is returned for every failure mode (missing header,
    unknown key, revoked device) — same reasoning as auth_service's
    generic invalid-login response: don't tell an attacker probing this
    endpoint whether a key almost matched something.

    Throttled per presented-key-hash before the DB lookup even runs (see
    core/rate_limit.py:check_device_request_rate) — added after an
    explicit V8 security review found these device-authenticated
    endpoints had no request throttling at all, unlike login.
    """
    generic = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing device credentials",
        headers={"WWW-Authenticate": "X-Device-Key"},
    )
    if not x_device_key:
        raise generic

    key_hash = hash_device_api_key(x_device_key)

    try:
        await check_device_request_rate(key_hash)
    except RateLimitExceeded as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e),
            headers={"Retry-After": str(e.retry_after_seconds)},
        )

    result = await db.execute(select(Device).where(Device.api_key_hash == key_hash))
    device = result.scalar_one_or_none()

    if device is None or device.status != DeviceStatus.ACTIVE:
        raise generic

    return device


def require_role(allowed_roles: Iterable[UserRole]):
    allowed = set(allowed_roles)

    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {[r.value for r in allowed]}",
            )
        return current_user

    return _check


def check_user_zone_access(user: User, zone_id: uuid.UUID) -> None:
    """Raises 403 Forbidden if user is assigned to a specific zone that does not match zone_id."""
    if user.role == UserRole.ADMIN:
        return
    if user.assigned_zone_id is not None and user.assigned_zone_id != zone_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied: account is restricted to assigned zone {user.assigned_zone_id}",
        )
