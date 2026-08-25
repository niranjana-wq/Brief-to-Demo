"""Placeholder domain model for `admins`. Separate table/entity from `users`
by design — admin auth never shares a session or token type with the
client lead flow. See models/user.py for the swap-to-SQLAlchemy note.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4


@dataclass
class Admin:
    email: str
    password_hash: str
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_login_at: datetime | None = None
