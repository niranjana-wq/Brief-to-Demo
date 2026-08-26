"""SQLAlchemy model for `users`.

Field names are unchanged from the in-memory placeholder dataclass this
replaced — repository.py's function signatures were always the contract,
so this swap didn't touch any router or schema.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.attempt import Attempt


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Screen edits (POST /modules/{id}/screen/edit) spend from the same
    # 3-trial cap as a full requirement submission but don't create a new
    # Attempt row, so they're tallied here instead — see
    # repository.get_trials_used(), the single place that adds this to
    # len(attempts) for the trials_used the client is shown everywhere.
    extra_trials_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # lazy="selectin": list_users_with_attempts() (admin dashboard) reads
    # user.attempts directly — this loads it as part of the same query
    # batch instead of a per-user lazy load, which asyncio SQLAlchemy
    # can't do implicitly anyway.
    attempts: Mapped[list[Attempt]] = relationship(Attempt, lazy="selectin", cascade="all, delete-orphan")
