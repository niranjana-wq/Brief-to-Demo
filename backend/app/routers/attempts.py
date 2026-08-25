"""POST /attempts — submit a requirement (+ optional file), run the 5-agent
pipeline, and return the generated spec in the shape the demo dashboard
expects. Enforces the 3-trials-per-email limit at the API layer (the
schema.sql trigger is the DB-level backstop once real Postgres is wired up)
and returns a clear "trials_exhausted" response rather than a raw error.
"""

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.core.config import get_settings
from app.db import repository
from app.schemas.attempt import AttemptResponse
from app.schemas.category import CategoryResponse
from app.schemas.evaluation import EvaluationResponse
from app.schemas.item import ItemResponse
from app.schemas.module import ModuleResponse
from app.services.agents.pipeline import PipelineRateLimited, run_pipeline
from app.services.storage.file_storage import save_file

router = APIRouter(prefix="/attempts", tags=["attempts"])


@router.post("", response_model=AttemptResponse, status_code=status.HTTP_201_CREATED)
async def create_attempt(
    email: str = Form(...),
    # aliased so this multipart form matches the camelCase convention every
    # other endpoint uses via CamelModel — the field name on the wire is
    # "requirementText", not "requirement_text"
    requirement_text: str = Form("", alias="requirementText"),
    file: UploadFile | None = File(None),
) -> AttemptResponse:
    settings = get_settings()

    if not requirement_text.strip() and file is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Provide a requirement description or attach a file.")

    user = await repository.get_or_create_user(email)
    trials_used = await repository.count_attempts_for_user(user.id)
    if trials_used >= settings.max_trials_per_email:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={"error": "trials_exhausted", "message": "All 3 free trials have been used for this email."},
        )

    attached_file_name = None
    attached_file_url = None
    attachment_text = None
    if file is not None:
        attached_file_name, attached_file_url, attachment_text = await save_file(file)

    attempt = await repository.create_attempt(
        user.id, requirement_text.strip(), attached_file_name, attached_file_url
    )

    try:
        result = await run_pipeline(attempt.id, requirement_text.strip(), attachment_text)
    except PipelineRateLimited as exc:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"error": "rate_limited", "message": "Gemini free-tier quota reached, try again shortly."},
            headers={"Retry-After": str(int(exc.retry_after_seconds))},
        ) from exc

    refreshed = await repository.get_attempt(attempt.id)
    trials_used_after = await repository.count_attempts_for_user(user.id)

    return AttemptResponse(
        attempt_id=attempt.id,
        agent_name=refreshed.agent_name,
        agent_tagline=refreshed.agent_tagline,
        input_label=refreshed.input_label,
        modules=[
            ModuleResponse(
                id=m.id,
                title=m.title,
                requirements=[r.requirement_text for r in m.requirements],
                preview_html=m.preview_html or "",
            )
            for m in result["modules"]
        ],
        categories=[
            CategoryResponse(id=c.id, name=c.name, description=c.description, color=c.color)
            for c in result["categories"]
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
            for i in result["items"]
        ],
        evaluation=EvaluationResponse(
            overall=refreshed.eval_overall,
            coverage=refreshed.eval_coverage,
            confidence=refreshed.eval_confidence,
            completeness=refreshed.eval_completeness,
        ),
        generation_ms=result["generation_ms"],
        trials_used=trials_used_after,
        trials_remaining=max(0, settings.max_trials_per_email - trials_used_after),
    )
