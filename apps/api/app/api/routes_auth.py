import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_role, oauth2_scheme
from app.core.config import settings
from app.core.rate_limit import check_lockout, check_and_record_failure, clear_failures, RateLimitExceeded
from app.core.security import create_access_token, hash_password, verify_password, revoke_token
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.enums import UserRole, UserStatus
from app.models.user import User
from app.schemas.user import (
    Token,
    UserCreate,
    UserLogin,
    UserOut,
    UserSignup,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    ResetPasswordRequest,
    UserProfileUpdate,
    UserPasswordChange,
)
from app.services.auth_service import authenticate_user, get_user_by_email

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Token)
async def login(
    payload: UserLogin,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    client_ip = request.client.host if request.client else None

    try:
        await check_lockout(payload.email)
    except RateLimitExceeded as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e),
            headers={"Retry-After": str(e.retry_after_seconds)},
        )

    user = await authenticate_user(db, payload.email, payload.password, ip_address=client_ip)

    if user is None:
        try:
            await check_and_record_failure(payload.email)
        except RateLimitExceeded as e:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(e),
                headers={"Retry-After": str(e.retry_after_seconds)},
            )
        # Generic message — never confirm/deny whether the email exists.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    if user.status == UserStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account registration pending administrator approval.",
        )

    if user.status == UserStatus.SUSPENDED or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account suspended. Contact administrator.",
        )

    await clear_failures(payload.email)
    token = create_access_token(subject=str(user.id), role=user.role.value)

    # Set secure HttpOnly cookie for web browsers when requested
    if request.headers.get("x-use-cookie") == "1" or request.query_params.get("cookie") == "true":
        response.set_cookie(
            key="access_token",
            value=token,
            httponly=True,
            samesite="lax",
            secure=False,
            max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    return Token(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    token: str | None = Depends(oauth2_scheme),
):
    raw_token = token or request.cookies.get("access_token")
    if raw_token:
        await revoke_token(raw_token)
    response.delete_cookie("access_token")
    return {"detail": "Logged out successfully"}


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.get("/profile", response_model=UserOut)
async def profile(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=UserOut)
async def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name
    if payload.organization is not None:
        current_user.organization = payload.organization

    db.add(current_user)
    await db.commit()
    await db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/change-password")
async def change_password(
    payload: UserPasswordChange,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    current_user.hashed_password = hash_password(payload.new_password)
    db.add(current_user)
    await db.commit()
    return {"detail": "Password updated successfully"}


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def signup(payload: UserSignup, request: Request, db: AsyncSession = Depends(get_db)):
    existing = await get_user_by_email(db, payload.email)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    new_user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        organization=payload.organization,
        role=payload.requested_role,
        status=UserStatus.PENDING,
        is_active=False,
        assigned_zone_id=payload.assigned_zone_id,
    )
    db.add(new_user)
    await db.flush()

    client_ip = request.client.host if request.client else None
    db.add(AuditLog(
        user_id=new_user.id,
        action="user_signed_up",
        entity_type="user",
        entity_id=str(new_user.id),
        details=f"Self-registration: org={payload.organization}, role={payload.requested_role.value}",
        ip_address=client_ip,
    ))
    await db.commit()
    await db.refresh(new_user)
    return UserOut.model_validate(new_user)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user = await get_user_by_email(db, payload.email)
    token = None
    if user:
        token = secrets.token_urlsafe(32)
        user.reset_token = token
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        client_ip = request.client.host if request.client else None
        db.add(AuditLog(
            user_id=user.id,
            action="password_reset_requested",
            entity_type="user",
            entity_id=str(user.id),
            details="Password reset token issued",
            ip_address=client_ip,
        ))
        await db.commit()

    return ForgotPasswordResponse(
        message="If the email is registered, a password reset token has been generated.",
        reset_token=token,
    )


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.reset_token == payload.token))
    user = result.scalar_one_or_none()

    if not user or not user.reset_token_expires_at or user.reset_token_expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token",
        )

    user.hashed_password = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None

    client_ip = request.client.host if request.client else None
    db.add(AuditLog(
        user_id=user.id,
        action="password_reset_completed",
        entity_type="user",
        entity_id=str(user.id),
        details="Password reset completed",
        ip_address=client_ip,
    ))
    await db.commit()
    return {"detail": "Password has been successfully reset"}


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role([UserRole.ADMIN])),
):
    existing = await get_user_by_email(db, payload.email)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    new_user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        organization=payload.organization,
        role=payload.role,
        status=UserStatus.ACTIVE,
        is_active=True,
        assigned_zone_id=payload.assigned_zone_id,
    )
    db.add(new_user)
    await db.flush()

    db.add(AuditLog(
        user_id=current_user.id,
        action="user_created",
        entity_type="user",
        entity_id=str(new_user.id),
        details=f"Created by {current_user.email}, role={payload.role.value}",
    ))
    await db.commit()
    await db.refresh(new_user)
    return UserOut.model_validate(new_user)
