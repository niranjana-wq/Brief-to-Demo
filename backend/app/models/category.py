"""Placeholder domain model for `categories` — routing/outcome buckets, a
separate dimension from modules. See models/user.py for the swap note.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID, uuid4


@dataclass
class Category:
    attempt_id: UUID
    name: str
    id: UUID = field(default_factory=uuid4)
    description: str | None = None
    color: str | None = None  # hex code, assigned server-side for consistency
    order_index: int = 0
