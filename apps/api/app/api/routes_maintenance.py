import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_user_zone_access, get_current_user, require_role
from app.db.session import get_db
from app.models.alert import Alert
from app.models.audit_log import AuditLog
from app.models.enums import UserRole, MaintenanceStatus, AlertStatus
from app.models.maintenance_record import MaintenanceRecord
from app.models.user import User
from app.models.water_zone import WaterZone
from app.schemas.nrw import MaintenanceRecordIn, MaintenanceRecordOut

router = APIRouter(prefix="/maintenance", tags=["maintenance"])

_writer = require_role([UserRole.ADMIN, UserRole.ENGINEER, UserRole.OPERATOR])

# Same "no backwards transitions through this endpoint" philosophy as
# alerts (see routes_alerts.py) — CANCELLED and COMPLETED are terminal;
# re-opening either is deliberate enough to be its own explicit action if
# ever needed, not a side effect of calling this endpoint again.
VALID_TRANSITIONS = {
    MaintenanceStatus.PENDING: {MaintenanceStatus.IN_PROGRESS, MaintenanceStatus.CANCELLED},
    MaintenanceStatus.IN_PROGRESS: {MaintenanceStatus.COMPLETED, MaintenanceStatus.CANCELLED},
    MaintenanceStatus.COMPLETED: set(),
    MaintenanceStatus.CANCELLED: set(),
}


@router.post("", response_model=MaintenanceRecordOut, status_code=status.HTTP_201_CREATED)
async def create_maintenance_task(
    payload: MaintenanceRecordIn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    check_user_zone_access(current_user, payload.zone_id)
    zone = await db.execute(select(WaterZone).where(WaterZone.id == payload.zone_id))
    if zone.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Zone not found")

    linked_alert = None
    if payload.alert_id is not None:
        result = await db.execute(select(Alert).where(Alert.id == payload.alert_id))
        linked_alert = result.scalar_one_or_none()
        if linked_alert is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
        if linked_alert.zone_id != payload.zone_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="alert_id does not belong to the specified zone_id.",
            )

    task = MaintenanceRecord(
        zone_id=payload.zone_id,
        alert_id=payload.alert_id,
        description=payload.description,
        assigned_to=payload.assigned_to,
        status=MaintenanceStatus.PENDING,
    )
    db.add(task)

    # Integration point: creating a maintenance task against an OPEN alert
    # means work has now been scheduled for it — acknowledge the alert
    # automatically rather than leaving it OPEN and disconnected from the
    # fact that someone is now handling it. Only OPEN -> ACKNOWLEDGED is
    # done here; an already-acknowledged or resolved alert is left as-is,
    # since forcing a state change on those would violate the same
    # terminal-state rules enforced in routes_alerts.py.
    if linked_alert is not None and linked_alert.status == AlertStatus.OPEN:
        linked_alert.status = AlertStatus.ACKNOWLEDGED

    await db.commit()
    await db.refresh(task)
    return task


@router.get("/{zone_id}", response_model=list[MaintenanceRecordOut])
async def list_maintenance_tasks(
    zone_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    check_user_zone_access(current_user, zone_id)
    result = await db.execute(
        select(MaintenanceRecord).where(MaintenanceRecord.zone_id == zone_id).order_by(MaintenanceRecord.created_at.desc())
    )
    return result.scalars().all()


@router.post("/{task_id}/transition", response_model=MaintenanceRecordOut)
async def transition_maintenance_task(
    task_id: uuid.UUID,
    new_status: MaintenanceStatus,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    result = await db.execute(select(MaintenanceRecord).where(MaintenanceRecord.id == task_id))
    task = result.scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maintenance task not found")

    check_user_zone_access(current_user, task.zone_id)

    allowed = VALID_TRANSITIONS.get(task.status, set())
    if new_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Cannot transition maintenance task from {task.status.value} to {new_status.value}. "
                   f"Valid next states from {task.status.value}: "
                   f"{[s.value for s in allowed] or 'none (terminal state)'}.",
        )

    old_status = task.status
    task.status = new_status
    if new_status == MaintenanceStatus.COMPLETED:
        task.completed_at = datetime.now(timezone.utc)

        # Integration point: completing the maintenance task that was
        # created FOR a given alert resolves that alert automatically.
        # This is the actual "close the loop" behavior — the alert exists
        # because of a problem, the maintenance task represents fixing it,
        # and closure of one should close the other rather than requiring
        # a human to remember to separately resolve the alert too.
        if task.alert_id is not None:
            alert_result = await db.execute(select(Alert).where(Alert.id == task.alert_id))
            linked_alert = alert_result.scalar_one_or_none()
            if linked_alert is not None and linked_alert.status != AlertStatus.RESOLVED:
                linked_alert.status = AlertStatus.RESOLVED
                linked_alert.resolved_at = datetime.now(timezone.utc)

    db.add(AuditLog(
        user_id=current_user.id,
        action="maintenance_transition",
        entity_type="maintenance_record",
        entity_id=str(task.id),
        details=f"{old_status.value} -> {new_status.value} by {current_user.email}",
    ))

    await db.commit()
    await db.refresh(task)
    return task
