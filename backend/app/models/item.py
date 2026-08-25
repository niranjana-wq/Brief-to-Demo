"""Placeholder domain model for `items` — the example records shown in the
demo's live preview. See models/user.py for the swap note.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID, uuid4


@dataclass
class Item:
    attempt_id: UUID
    title: str
    content: str
    confidence: int  # 0-100
    id: UUID = field(default_factory=uuid4)
    module_id: UUID | None = None
    category_id: UUID | None = None
    reasoning: str | None = None
    order_index: int = 0
