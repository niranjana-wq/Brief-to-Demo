"""PATCH /modules/{id}/requirements — client-side edits to AI-generated
requirement bullets, made in the demo dashboard's per-module review step.
Every edit marks is_client_edited=true on that specific row rather than
silently overwriting the AI-generated line.

PUT /modules/{id}/requirements is the bulk variant the frontend actually
calls: the review UI edits requirements locally by array position with no
network call per keystroke, then syncs the module's final list once, on
confirm — see ModuleResponse.requirements (list[str]) in schemas/module.py
for why there's no per-line id for the client to address individually here.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.core.config import get_settings
from app.db import repository
from app.schemas.module import (
    AddRequirementRequest,
    EditScreenRequest,
    EditScreenResponse,
    ModuleRequirementResponse,
    ModuleResponse,
    ReplaceRequirementsRequest,
    UpdateRequirementRequest,
)
from app.services.agents.pipeline import PipelineRateLimited, run_agent_call
from app.services.agents.screen_generator import generate_screen

router = APIRouter(prefix="/modules", tags=["modules"])


def _to_module_response(module) -> ModuleResponse:
    return ModuleResponse(
        id=module.id,
        title=module.title,
        requirements=[r.requirement_text for r in module.requirements],
        preview_html=module.preview_html or "",
    )


@router.put("/{module_id}/requirements", response_model=ModuleResponse)
async def replace_module_requirements(
    module_id: UUID, payload: ReplaceRequirementsRequest
) -> ModuleResponse:
    module = await repository.get_module(module_id)
    if module is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Module not found.")
    updated = await repository.replace_requirements(module_id, payload.requirements)
    return _to_module_response(updated)


@router.post("/{module_id}/screen/edit", response_model=EditScreenResponse)
async def edit_module_screen(module_id: UUID, payload: EditScreenRequest) -> EditScreenResponse:
    """Regenerates ONLY this module's previewHtml, scoped to a client's
    free-text change request — every other module, category, item, and the
    evaluation score are untouched (this never re-enters run_pipeline).

    Spends one of the 3 free trials, same cap as a full requirement
    submission — see User.extra_trials_used / repository.get_trials_used().
    """
    module = await repository.get_module(module_id)
    if module is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Module not found.")

    attempt = await repository.get_attempt(module.attempt_id)
    if attempt is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attempt not found.")

    settings = get_settings()
    trials_used = await repository.get_trials_used(attempt.user_id)
    if trials_used >= settings.max_trials_per_email:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail={"error": "trials_exhausted", "message": "All 3 free trials have been used for this email."},
        )

    try:
        result = await run_agent_call(
            module.attempt_id,
            f"screen_generator_edit:{module_id}",
            generate_screen(
                module.title,
                [r.requirement_text for r in module.requirements],
                attempt.agent_name or "Agent",
                attempt.agent_tagline or "",
                edit_instruction=payload.instruction,
                existing_html=module.preview_html or "",
            ),
        )
    except PipelineRateLimited as exc:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"error": "rate_limited", "message": "Gemini free-tier quota reached, try again shortly."},
            headers={"Retry-After": str(int(exc.retry_after_seconds))},
        ) from exc

    updated = await repository.set_module_preview_html(module_id, result["html"])
    await repository.increment_extra_trial(attempt.user_id)
    trials_used_after = trials_used + 1
    trials_remaining = max(0, settings.max_trials_per_email - trials_used_after)

    return EditScreenResponse(
        id=updated.id,
        title=updated.title,
        requirements=[r.requirement_text for r in updated.requirements],
        preview_html=updated.preview_html or "",
        trials_used=trials_used_after,
        trials_remaining=trials_remaining,
        trials_exhausted=trials_remaining <= 0,
    )


@router.post(
    "/{module_id}/requirements",
    response_model=ModuleRequirementResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_module_requirement(
    module_id: UUID, payload: AddRequirementRequest
) -> ModuleRequirementResponse:
    module = await repository.get_module(module_id)
    if module is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Module not found.")
    req = await repository.add_requirement(module_id, payload.text)
    return ModuleRequirementResponse(id=req.id, text=req.requirement_text, is_client_edited=req.is_client_edited)


@router.patch("/{module_id}/requirements/{requirement_id}", response_model=ModuleRequirementResponse)
async def update_module_requirement(
    module_id: UUID, requirement_id: UUID, payload: UpdateRequirementRequest
) -> ModuleRequirementResponse:
    try:
        req = await repository.update_requirement(module_id, requirement_id, payload.text)
    except KeyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Requirement not found.") from exc
    return ModuleRequirementResponse(id=req.id, text=req.requirement_text, is_client_edited=req.is_client_edited)


@router.delete("/{module_id}/requirements/{requirement_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_module_requirement(module_id: UUID, requirement_id: UUID) -> None:
    await repository.delete_requirement(module_id, requirement_id)
