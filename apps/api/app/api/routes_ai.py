import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import check_user_zone_access, get_current_user, require_role
from app.db.session import get_db
from app.models.ai_prediction import AIPrediction
from app.models.enums import UserRole
from app.models.nrw_record import NRWRecord
from app.models.user import User
from app.schemas.nrw import AIPredictionOut
from app.services.ai_service import predict_for_nrw_record, FeatureExtractionError
from app.ai.inference import ModelNotAvailableError

router = APIRouter(prefix="/ai", tags=["ai"])

_writer = require_role([UserRole.ADMIN, UserRole.ENGINEER])


@router.post("/predict/{nrw_record_id}", response_model=AIPredictionOut, status_code=status.HTTP_201_CREATED)
async def predict_anomaly(
    nrw_record_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    result = await db.execute(select(NRWRecord).where(NRWRecord.id == nrw_record_id))
    nrw_record = result.scalar_one_or_none()
    if nrw_record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="NRW record not found")

    # zone_id isn't a path/body param here — it's only known once the
    # NRW record is loaded — so the check has to happen after the fetch,
    # not before it like in routes_nrw.py.
    check_user_zone_access(current_user, nrw_record.zone_id)

    try:
        prediction = await predict_for_nrw_record(db, nrw_record)
    except ModelNotAvailableError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except FeatureExtractionError as e:
        # 422 — legitimate "not enough sensor data yet" outcome, not a server bug.
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))

    return prediction


@router.get("/predictions/{zone_id}", response_model=list[AIPredictionOut])
async def list_predictions(
    zone_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    check_user_zone_access(current_user, zone_id)
    result = await db.execute(
        select(AIPrediction).where(AIPrediction.zone_id == zone_id).order_by(AIPrediction.created_at.desc())
    )
    return result.scalars().all()
