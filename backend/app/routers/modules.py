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

from app.db import repository
from app.schemas.module import (
    AddRequirementRequest,
    ModuleRequirementResponse,
    ModuleResponse,
    ReplaceRequirementsRequest,
    UpdateRequirementRequest,
)

router = APIRouter(prefix="/modules", tags=["modules"])


@router.put("/{module_id}/requirements", response_model=ModuleResponse)
async def replace_module_requirements(
    module_id: UUID, payload: ReplaceRequirementsRequest
) -> ModuleResponse:
    module = await repository.get_module(module_id)
    if module is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Module not found.")
    updated = await repository.replace_requirements(module_id, payload.requirements)
    return ModuleResponse(
        id=updated.id,
        title=updated.title,
        requirements=[r.requirement_text for r in updated.requirements],
        preview_html=updated.preview_html or "",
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
