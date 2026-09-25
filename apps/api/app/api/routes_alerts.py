import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_user_zone_access, get_current_user, require_role
from app.db.session import get_db
from app.models.alert import Alert
from app.models.audit_log import AuditLog
from app.models.enums import UserRole, AlertStatus
from app.models.user import User
from app.schemas.nrw import AlertOut

router = APIRouter(prefix="/alerts", tags=["alerts"])

_writer = require_role([UserRole.ADMIN, UserRole.ENGINEER, UserRole.OPERATOR])

# Valid forward transitions only — an alert cannot go backwards (e.g.
# RESOLVED -> OPEN) through this endpoint. Re-opening a resolved alert, if
# ever needed, is a deliberate enough action that it should be a distinct,
# explicit operation, not a side effect of calling the same transition
# endpoint with a different status value.
VALID_TRANSITIONS = {
    AlertStatus.OPEN: {AlertStatus.ACKNOWLEDGED, AlertStatus.RESOLVED},
    AlertStatus.ACKNOWLEDGED: {AlertStatus.RESOLVED},
    AlertStatus.RESOLVED: set(),
}


@router.get("/{zone_id}", response_model=list[AlertOut])
async def list_alerts(
    zone_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    check_user_zone_access(current_user, zone_id)
    result = await db.execute(
        select(Alert).where(Alert.zone_id == zone_id).order_by(Alert.created_at.desc())
    )
    return result.scalars().all()


@router.post("/{alert_id}/transition", response_model=AlertOut)
async def transition_alert(
    alert_id: uuid.UUID,
    new_status: AlertStatus,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")

    check_user_zone_access(current_user, alert.zone_id)

    allowed = VALID_TRANSITIONS.get(alert.status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Cannot transition alert from {alert.status.value} to {new_status.value}. "
                   f"Valid next states from {alert.status.value}: "
                   f"{[s.value for s in allowed] or 'none (terminal state)'}.",
        )

    old_status = alert.status
    alert.status = new_status
    if new_status == AlertStatus.RESOLVED:
        alert.resolved_at = datetime.now(timezone.utc)

    db.add(AuditLog(
        user_id=current_user.id,
        action="alert_transition",
        entity_type="alert",
        entity_id=str(alert.id),
        details=f"{old_status.value} -> {new_status.value} by {current_user.email}",
    ))

    await db.commit()
    await db.refresh(alert)
    return alert
