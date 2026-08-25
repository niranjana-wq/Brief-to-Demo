"""Placeholder domain models for `modules` and `module_requirements`.

Requirements are their own entity (not a plain list of strings on Module)
because the client edits/adds/removes them individually in the demo
dashboard — each needs its own is_client_edited flag and identity, not a
blob that gets diffed manually. See models/user.py for the swap note.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4


@dataclass
class ModuleRequirement:
    module_id: UUID
    requirement_text: str
    id: UUID = field(default_factory=uuid4)
    order_index: int = 0
    is_client_edited: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class Module:
    attempt_id: UUID
    title: str
    id: UUID = field(default_factory=uuid4)
    order_index: int = 0
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    requirements: list[ModuleRequirement] = field(default_factory=list)
    # AI-generated (or safe-placeholder-fallback) HTML/CSS/JS mockup screen
    # for this module — see services/agents/screen_generator.py for
    # generation + validation and schemas/module.py for the rendering
    # contract this MUST be treated under (sandboxed iframe only). Not yet
    # a real schema.sql column — added here ahead of the real migration,
    # same placeholder status as everything else in this file.
    preview_html: str | None = None
