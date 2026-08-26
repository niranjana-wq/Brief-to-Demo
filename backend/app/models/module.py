"""SQLAlchemy models for `modules` and `module_requirements`.

Requirements are their own table (not a plain string array on modules)
because the client edits/adds/removes them individually in the demo
dashboard — each needs its own is_client_edited flag and identity, not a
blob that gets diffed manually.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ModuleRequirement(Base):
    __tablename__ = "module_requirements"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    module_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("modules.id"), nullable=False, index=True
    )
    requirement_text: Mapped[str] = mapped_column(Text, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_client_edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Module(Base):
    __tablename__ = "modules"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("attempts.id"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    # AI-generated (or safe-placeholder-fallback) HTML/CSS/JS mockup screen
    # for this module — see services/agents/screen_generator.py for
    # generation + validation and schemas/module.py for the rendering
    # contract this MUST be treated under (sandboxed iframe only).
    preview_html: Mapped[str | None] = mapped_column(Text, default=None)

    # lazy="selectin": every caller that loads a Module immediately reads
    # .requirements (schemas, the pipeline, the requirements routers) — this
    # loads it as part of the same query instead of a lazy per-access load,
    # which asyncio SQLAlchemy can't do implicitly outside an open session
    # anyway. cascade="all, delete-orphan" so replace_requirements()/
    # delete_requirement() reassigning or trimming this list issues real
    # DELETEs for the removed rows, not orphaned data.
    requirements: Mapped[list[ModuleRequirement]] = relationship(
        ModuleRequirement,
        lazy="selectin",
        cascade="all, delete-orphan",
        order_by=ModuleRequirement.order_index,
    )
