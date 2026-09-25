"""
Admin User Management routes.
Dedicated endpoints for managing utility personnel accounts, status lifecycle
(approval/suspension), role authorization, and zone-level restrictions.
"""
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_role
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.enums import UserRole, UserStatus
from app.models.user import User
from app.models.water_zone import WaterZone
from app.schemas.user import (
    AssignUserZoneRequest,
    UpdateUserRoleRequest,
    UpdateUserStatusRequest,
    UserOut,
)

router = APIRouter(prefix="/admin/users", tags=["admin-users"])
_admin_only = require_role([UserRole.ADMIN])


@router.get("", response_model=list[UserOut])
async def list_users(
    role: Optional[UserRole] = Query(default=None),
    user_status: Optional[UserStatus] = Query(default=None, alias="status"),
    zone_id: Optional[uuid.UUID] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_admin_only),
):
    query = select(User).order_by(User.created_at.desc())
    if role:
        query = query.where(User.role == role)
    if user_status:
        query = query.where(User.status == user_status)
    if zone_id:
        query = query.where(User.assigned_zone_id == zone_id)

    query = query.offset(skip).limit(limit)
    result = await db.execute(query)
    users = result.scalars().all()
    return [UserOut.model_validate(u) for u in users]


@router.get("/{user_id}", response_model=UserOut)
async def get_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_admin_only),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserOut.model_validate(user)


@router.put("/{user_id}/status", response_model=UserOut)
async def update_user_status(
    user_id: uuid.UUID,
    payload: UpdateUserStatusRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_admin_only),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    old_status = user.status
    user.status = payload.status
    user.is_active = (payload.status == UserStatus.ACTIVE)

    db.add(user)
    db.add(AuditLog(
        user_id=current_user.id,
        action="user_status_changed",
        entity_type="user",
        entity_id=str(user.id),
        details=f"Status changed from {old_status.value} to {payload.status.value}",
    ))
    await db.commit()
    await db.refresh(user)
    return UserOut.model_validate(user)


@router.put("/{user_id}/role", response_model=UserOut)
async def update_user_role(
    user_id: uuid.UUID,
    payload: UpdateUserRoleRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_admin_only),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    old_role = user.role
    user.role = payload.role

    db.add(user)
    db.add(AuditLog(
        user_id=current_user.id,
        action="user_role_changed",
        entity_type="user",
        entity_id=str(user.id),
        details=f"Role changed from {old_role.value} to {payload.role.value}",
    ))
    await db.commit()
    await db.refresh(user)
    return UserOut.model_validate(user)


@router.put("/{user_id}/assign-zone", response_model=UserOut)
async def assign_user_zone(
    user_id: uuid.UUID,
    payload: AssignUserZoneRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_admin_only),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if payload.assigned_zone_id is not None:
        zone_result = await db.execute(select(WaterZone).where(WaterZone.id == payload.assigned_zone_id))
        zone = zone_result.scalar_one_or_none()
        if not zone:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="WaterZone not found")

    user.assigned_zone_id = payload.assigned_zone_id

    db.add(user)
    db.add(AuditLog(
        user_id=current_user.id,
        action="user_zone_assigned",
        entity_type="user",
        entity_id=str(user.id),
        details=f"Assigned zone updated to {payload.assigned_zone_id}",
    ))
    await db.commit()
    await db.refresh(user)
    return UserOut.model_validate(user)
