"""Schema for one example item shown in the demo's live preview."""

from uuid import UUID

from app.schemas.base import CamelModel


class ItemResponse(CamelModel):
    id: UUID
    title: str
    content: str
    category_id: UUID | None = None
    module_id: UUID | None = None
    confidence: int
    reasoning: str | None = None
