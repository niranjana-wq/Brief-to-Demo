"""POST /leads — email capture + trial status, mirroring the frontend's
email step (which used to just save an empty-attempts lead record locally)
before the requirement flow starts.
"""

from fastapi import APIRouter

from app.core.config import get_settings
from app.db import repository
from app.schemas.user import LeadCreateRequest, LeadResponse

router = APIRouter(prefix="/leads", tags=["leads"])


@router.post("", response_model=LeadResponse)
async def create_lead(payload: LeadCreateRequest) -> LeadResponse:
    settings = get_settings()
    user = await repository.get_or_create_user(payload.email)
    trials_used = await repository.count_attempts_for_user(user.id)
    trials_remaining = max(0, settings.max_trials_per_email - trials_used)

    return LeadResponse(
        user_id=user.id,
        email=user.email,
        trials_used=trials_used,
        trials_remaining=trials_remaining,
        can_attempt=trials_remaining > 0,
    )
