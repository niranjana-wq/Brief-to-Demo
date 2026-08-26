"""POST /leads — email capture + trial status, mirroring the frontend's
email step (which used to just save an empty-attempts lead record locally)
before the requirement flow starts.
"""

from fastapi import APIRouter, Query

from app.core.config import get_settings
from app.db import repository
from app.models.attempt import AttemptStatus
from app.schemas.attempt import AttemptResponse
from app.schemas.category import CategoryResponse
from app.schemas.evaluation import EvaluationResponse
from app.schemas.item import ItemResponse
from app.schemas.module import ModuleResponse
from app.schemas.user import LeadCreateRequest, LeadResponse

router = APIRouter(prefix="/leads", tags=["leads"])


@router.post("", response_model=LeadResponse)
async def create_lead(payload: LeadCreateRequest) -> LeadResponse:
    settings = get_settings()
    user = await repository.get_or_create_user(payload.email)
    trials_used = await repository.get_trials_used(user.id)
    trials_remaining = max(0, settings.max_trials_per_email - trials_used)

    return LeadResponse(
        user_id=user.id,
        email=user.email,
        trials_used=trials_used,
        trials_remaining=trials_remaining,
        can_attempt=trials_remaining > 0,
    )


@router.get("/approved-demos", response_model=list[AttemptResponse])
async def get_approved_demos(email: str = Query(...)) -> list[AttemptResponse]:
    """Email-only lookup (no password) so a client can come back later and
    see the demo(s) they approved — matches the current low-friction flow,
    which never asked them to set one. Anyone who knows the email can see
    that email's approved demos; acceptable for a sales-demo tool, not a
    pattern to reuse for anything sensitive.
    """
    settings = get_settings()
    user = await repository.get_user_by_email(email)
    if user is None:
        return []

    attempts = await repository.list_attempts_for_user(user.id)
    trials_used = await repository.get_trials_used(user.id)
    trials_remaining = max(0, settings.max_trials_per_email - trials_used)

    approved = [a for a in attempts if a.status == AttemptStatus.APPROVED]
    result = []
    for a in approved:
        modules = await repository.list_modules_for_attempt(a.id)
        categories = await repository.list_categories_for_attempt(a.id)
        items = await repository.list_items_for_attempt(a.id)
        result.append(
            AttemptResponse(
                attempt_id=a.id,
                agent_name=a.agent_name or "Generated Agent",
                agent_tagline=a.agent_tagline or "",
                input_label=a.input_label or "Incoming Items",
                modules=[
                    ModuleResponse(
                        id=m.id,
                        title=m.title,
                        requirements=[r.requirement_text for r in m.requirements],
                        preview_html=m.preview_html or "",
                    )
                    for m in modules
                ],
                categories=[
                    CategoryResponse(id=c.id, name=c.name, description=c.description, color=c.color)
                    for c in categories
                ],
                items=[
                    ItemResponse(
                        id=i.id,
                        title=i.title,
                        content=i.content,
                        category_id=i.category_id,
                        module_id=i.module_id,
                        confidence=i.confidence,
                        reasoning=i.reasoning,
                    )
                    for i in items
                ],
                evaluation=EvaluationResponse(
                    overall=a.eval_overall or 0.0,
                    coverage=a.eval_coverage or 0,
                    confidence=a.eval_confidence or 0,
                    completeness=a.eval_completeness or 0,
                ),
                generation_ms=a.generation_ms or 0,
                trials_used=trials_used,
                trials_remaining=trials_remaining,
            )
        )
    return result
