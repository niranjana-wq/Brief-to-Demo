"""Placeholder domain model for `attempts` — one row per generation cycle,
i.e. "1 of the 3 trials" for a given user. See models/user.py for the
swap-to-SQLAlchemy note.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4


class AttemptStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass
class Attempt:
    user_id: UUID
    requirement_text: str
    id: UUID = field(default_factory=uuid4)

    attached_file_name: str | None = None
    attached_file_url: str | None = None

    agent_name: str | None = None
    agent_tagline: str | None = None
    input_label: str | None = None

    # Computed server-side by the Evaluator agent — never trust/reuse a
    # score sent from the client.
    eval_overall: float | None = None
    eval_coverage: int | None = None
    eval_confidence: int | None = None
    eval_completeness: int | None = None

    status: AttemptStatus = AttemptStatus.PENDING
    generation_ms: int | None = None

    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
