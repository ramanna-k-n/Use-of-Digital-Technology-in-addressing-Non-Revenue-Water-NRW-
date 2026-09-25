import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.services.data_source_service import (
    simulate_zone_readings, SimulationError, import_water_readings_csv,
)
from app.services.nrw_service import calculate_nrw, InsufficientDataError
from app.services.ai_service import predict_for_nrw_record, FeatureExtractionError
from app.ai.inference import ModelNotAvailableError
from app.schemas.nrw import NRWRecordOut, AIPredictionOut

router = APIRouter(prefix="/data-sources", tags=["data-sources"])

_writer = require_role([UserRole.ADMIN, UserRole.ENGINEER])


@router.post("/simulate/{zone_id}")
async def simulate_readings(
    zone_id: uuid.UUID,
    hours: int = 24,
    interval_minutes: int = 10,
    scenario: str = "normal",
    seed: int | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    """
    Generates and inserts realistic sensor readings for a zone's actual
    sensors, for demo/testing purposes — no physical hardware required.
    scenario=normal produces baseline behavior; scenario=leak reproduces
    the same signal shape (elevated night flow, gradual pressure drop) the
    AI model was trained to recognize.
    """
    try:
        result = await simulate_zone_readings(db, zone_id, hours, interval_minutes, scenario, seed=seed)
    except SimulationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    return result


@router.post("/demo/{zone_id}")
async def run_demo(
    zone_id: uuid.UUID,
    hours: int = 24,
    interval_minutes: int = 10,
    scenario: str = "normal",
    seed: int | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    """
    One-click walkthrough for a live demo or viva: simulate readings +
    consumption for a zone, calculate NRW on the exact simulated period,
    then run the AI prediction on that NRW record — all three steps
    chained, returning everything needed to show "leak scenario in, risk
    score out" in a single request instead of four separate curl calls.

    This calls the SAME service functions the individual endpoints use
    (simulate_zone_readings, calculate_nrw, predict_for_nrw_record) — it is
    convenience composition, not a separate code path with different
    behavior from what you'd get calling each step by hand.

    Repeated calls on the SAME zone are now safe: each zone has its own
    private, monotonically advancing virtual timeline (see
    simulate_zone_readings docstring), so a second call continues from
    where the first left off rather than overlapping it. This was a real
    bug in an earlier version — found by actually running the demo twice
    in a row and getting a confusing negative NRW from mixed overlapping
    windows — fixed properly rather than just documented as a limitation.
    """
    try:
        sim_result = await simulate_zone_readings(db, zone_id, hours, interval_minutes, scenario, seed=seed)
    except SimulationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"Simulation failed: {e}")

    period_start = datetime.fromisoformat(sim_result["period_start"])
    period_end = datetime.fromisoformat(sim_result["period_end"])

    try:
        nrw_record = await calculate_nrw(db, zone_id, period_start, period_end)
    except InsufficientDataError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Simulation succeeded but NRW calculation failed: {e}",
        )

    ai_prediction = None
    ai_error = None
    try:
        ai_prediction = await predict_for_nrw_record(db, nrw_record)
    except ModelNotAvailableError as e:
        ai_error = f"Model not available: {e}"
    except FeatureExtractionError as e:
        # Legitimate outcome, e.g. no night-window sample fell inside a
        # short simulated period — report it, don't fail the whole demo.
        ai_error = f"AI feature extraction failed: {e}"

    return {
        "simulation": sim_result,
        "nrw_record": NRWRecordOut.model_validate(nrw_record),
        "ai_prediction": AIPredictionOut.model_validate(ai_prediction) if ai_prediction else None,
        "ai_error": ai_error,
    }


@router.post("/import-csv")
async def import_csv(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_writer),
):
    """
    Bulk-imports water readings from a CSV (columns: sensor_id, value, unit,
    recorded_at). Every row is validated exactly like a single live API
    call — bad rows are reported and skipped, not silently dropped, and
    don't abort the rows that ARE valid.
    """
    content = await file.read()
    result = await import_water_readings_csv(db, content)
    return {
        "filename": file.filename,
        "imported": result.imported,
        "failed": len(result.errors),
        "errors": result.errors[:50],  # cap response size on a pathologically bad file
    }
