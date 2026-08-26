"""Schemas for admin auth and the two admin console tabs (Dashboard,
Clients) plus the client detail modal.
"""

from datetime import datetime
from uuid import UUID

from app.schemas.base import CamelModel
from app.schemas.module import ModuleResponse

# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


class AdminLoginRequest(CamelModel):
    email: str
    password: str


class AdminLoginResponse(CamelModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


# ---------------------------------------------------------------------------
# Shared attempt shape — used by both the recent-activity feed and the
# client detail modal, so one schema serves both.
# ---------------------------------------------------------------------------


class ClientAttempt(CamelModel):
    attempt_id: UUID
    requirement: str
    attached_file_name: str | None
    agent_name: str | None
    approved: bool | None
    # Populated only in the client detail modal (GET /admin/clients/{id}),
    # not in the dashboard's recent-activity feed — that list can be long
    # and doesn't need every attempt's full previewHtml payload.
    modules: list[ModuleResponse] = []


# ---------------------------------------------------------------------------
# Dashboard tab
# ---------------------------------------------------------------------------


class ChartDay(CamelModel):
    label: str
    count: int


class RecentActivityItem(CamelModel):
    lead_id: UUID
    email: str
    updated_at: datetime
    # Full array, not a precomputed count — the frontend reads
    # `l.attempts.length` directly, so the wire shape needs to match that.
    attempts: list[ClientAttempt]
    status: str


class AdminStatsResponse(CamelModel):
    tried7: int
    tried30: int
    tried90: int
    approved: int
    approved_pct: int
    avg_trials: float
    premium: int
    premium_pct: int
    total: int
    chart_days: list[ChartDay]
    recent_activity: list[RecentActivityItem]


# ---------------------------------------------------------------------------
# Clients tab + detail modal
# ---------------------------------------------------------------------------


class ClientSummary(CamelModel):
    lead_id: UUID
    email: str
    is_premium: bool
    approved_agent_name: str | None
    updated_at: datetime


class ClientDetail(CamelModel):
    lead_id: UUID
    email: str
    created_at: datetime
    updated_at: datetime
    is_premium: bool
    attempts: list[ClientAttempt]
