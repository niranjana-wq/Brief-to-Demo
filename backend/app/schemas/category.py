"""Schema for one routing/outcome category — a separate dimension from
modules; this is what each example item gets sorted into.
"""

from uuid import UUID

from app.schemas.base import CamelModel


class CategoryResponse(CamelModel):
    id: UUID
    name: str
    description: str | None = None
    color: str | None = None
