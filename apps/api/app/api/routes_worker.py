from fastapi import APIRouter, Depends

from app.api.deps import require_role
from app.models.enums import UserRole
from app.models.user import User
from app.workers.analysis_worker import process_pending_zones

router = APIRouter(prefix="/worker", tags=["worker"])

_admin_only = require_role([UserRole.ADMIN])


@router.post("/run-once")
async def trigger_worker_cycle(current_user: User = Depends(_admin_only)):
    """
    Manually triggers one cycle of the background automation logic — the
    same function the standalone worker loop (app/workers/worker.py) calls
    on its own schedule. Admin-only: this processes data across ALL zones,
    not a single zone's data, so it is a broader-impact action than the
    per-zone endpoints elsewhere in the API.
    """
    results = await process_pending_zones()
    return {"zones_processed": len(results), "results": results}
