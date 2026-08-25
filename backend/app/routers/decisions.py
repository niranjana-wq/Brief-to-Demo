"""POST /attempts/{id}/approve and /reject — the demo dashboard's decision
bar. Trial count is derived from attempts-per-user (never a separate
counter column), so it can't drift out of sync; the 3rd rejection reports
trials_exhausted=true so the frontend can show the "exhausted" screen.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.core.config import get_settings
from app.db import repository
from app.models.attempt import AttemptStatus
from app.schemas.attempt import DecisionResponse

router = APIRouter(prefix="/attempts", tags=["decisions"])


async def _decide(attempt_id: UUID, new_status: AttemptStatus) -> DecisionResponse:
    settings = get_settings()
    attempt = await repository.get_attempt(attempt_id)
    if attempt is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attempt not found.")

    updated = await repository.set_attempt_status(attempt_id, new_status)
    trials_used = await repository.count_attempts_for_user(updated.user_id)
    trials_remaining = max(0, settings.max_trials_per_email - trials_used)

    return DecisionResponse(
        attempt_id=updated.id,
        status=updated.status.value,
        trials_used=trials_used,
        trials_remaining=trials_remaining,
        trials_exhausted=new_status == AttemptStatus.REJECTED and trials_remaining == 0,
    )


@router.post("/{attempt_id}/approve", response_model=DecisionResponse)
async def approve_attempt(attempt_id: UUID) -> DecisionResponse:
    return await _decide(attempt_id, AttemptStatus.APPROVED)


@router.post("/{attempt_id}/reject", response_model=DecisionResponse)
async def reject_attempt(attempt_id: UUID) -> DecisionResponse:
    return await _decide(attempt_id, AttemptStatus.REJECTED)
