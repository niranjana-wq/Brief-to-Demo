"""Placeholder domain model for `users`.

Currently a plain dataclass backing the in-memory store (see
db/memory_store.py). Becomes a real SQLAlchemy model inheriting from
db.base.Base once the schema.sql migration lands — field names already
mirror that target schema so the swap is mechanical, not a redesign.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4


@dataclass
class User:
    email: str
    id: UUID = field(default_factory=uuid4)
    is_premium: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
