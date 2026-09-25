"""
Auth service. Route handlers stay thin; this is where the actual logic and
audit-log writes live, so the same logic is reusable/testable without going
through HTTP.
"""
import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.audit_log import AuditLog
from app.core.security import verify_password


from app.models.enums import UserStatus


async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> Optional[User]:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def authenticate_user(
    db: AsyncSession, email: str, password: str, ip_address: Optional[str] = None
) -> Optional[User]:
    """
    Returns the User if password matches, None on failure. Writes an audit_log
    row on both attempts.
    """
    user = await get_user_by_email(db, email)

    if user is None or not verify_password(password, user.hashed_password):
        db.add(AuditLog(
            user_id=user.id if user else None,
            action="login_failed",
            entity_type="user",
            entity_id=email,
            details="Invalid credentials",
            ip_address=ip_address,
        ))
        await db.commit()
        return None

    action = "login_success"
    if user.status != UserStatus.ACTIVE or not user.is_active:
        action = f"login_blocked_{user.status.value}"

    db.add(AuditLog(
        user_id=user.id,
        action=action,
        entity_type="user",
        entity_id=str(user.id),
        ip_address=ip_address,
    ))
    await db.commit()
    return user
