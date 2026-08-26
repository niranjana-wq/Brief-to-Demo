"""SQLAlchemy model for `attempts` — one row per generation cycle, i.e.
"1 of the 3 trials" for a given user.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SAEnum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AttemptStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Attempt(Base):
    __tablename__ = "attempts"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    requirement_text: Mapped[str] = mapped_column(Text, nullable=False)

    attached_file_name: Mapped[str | None] = mapped_column(String, default=None)
    attached_file_url: Mapped[str | None] = mapped_column(String, default=None)

    agent_name: Mapped[str | None] = mapped_column(String, default=None)
    agent_tagline: Mapped[str | None] = mapped_column(String, default=None)
    input_label: Mapped[str | None] = mapped_column(String, default=None)

    # Computed server-side by the Evaluator agent — never trust/reuse a
    # score sent from the client.
    eval_overall: Mapped[float | None] = mapped_column(Float, default=None)
    eval_coverage: Mapped[int | None] = mapped_column(Integer, default=None)
    eval_confidence: Mapped[int | None] = mapped_column(Integer, default=None)
    eval_completeness: Mapped[int | None] = mapped_column(Integer, default=None)

    status: Mapped[AttemptStatus] = mapped_column(
        SAEnum(AttemptStatus, name="attempt_status"), default=AttemptStatus.PENDING, nullable=False
    )
    generation_ms: Mapped[int | None] = mapped_column(Integer, default=None)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
