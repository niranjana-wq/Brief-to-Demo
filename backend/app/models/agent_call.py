"""SQLAlchemy model for `agent_calls` — one row per individual Gemini call
within a pipeline run. Purely for observability: given the free-tier rate
limits, we need to see exactly which agent failed, how long it took, and
whether it was a 429.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AgentCallStatus(str, Enum):
    SUCCESS = "success"
    ERROR = "error"
    RATE_LIMITED = "rate_limited"
    TIMEOUT = "timeout"


class AgentCall(Base):
    __tablename__ = "agent_calls"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("attempts.id"), nullable=False, index=True
    )
    agent_name: Mapped[str] = mapped_column(String, nullable=False)  # e.g. 'requirement_analyzer'
    status: Mapped[AgentCallStatus] = mapped_column(SAEnum(AgentCallStatus, name="agent_call_status"), nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(Integer, default=None)
    error_message: Mapped[str | None] = mapped_column(Text, default=None)
    tokens_used: Mapped[int | None] = mapped_column(Integer, default=None)  # tracked against Gemini TPM/RPD budgets
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
