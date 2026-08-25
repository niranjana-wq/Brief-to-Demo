"""Placeholder domain model for `agent_calls` — one row per individual
Gemini call within a pipeline run. Purely for observability: given the
free-tier rate limits, we need to see exactly which agent failed, how long
it took, and whether it was a 429. See models/user.py for the swap note.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4


class AgentCallStatus(str, Enum):
    SUCCESS = "success"
    ERROR = "error"
    RATE_LIMITED = "rate_limited"
    TIMEOUT = "timeout"


@dataclass
class AgentCall:
    attempt_id: UUID
    agent_name: str  # e.g. 'requirement_analyzer', 'module_decomposer'
    status: AgentCallStatus
    id: UUID = field(default_factory=uuid4)
    latency_ms: int | None = None
    error_message: str | None = None
    tokens_used: int | None = None  # for tracking against Gemini TPM/RPD budgets
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
