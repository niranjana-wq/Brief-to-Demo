"""GET /admin/stats, /admin/clients, /admin/clients/{id} — the Dashboard
and Clients tabs plus the client detail modal. Every route here requires a
valid admin JWT (see core.security.require_admin).
"""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import require_admin
from app.db import repository
from app.models.attempt import Attempt, AttemptStatus
from app.schemas.admin import (
    AdminStatsResponse,
    ChartDay,
    ClientAttempt,
    ClientDetail,
    ClientSummary,
    RecentActivityItem,
)
from app.schemas.module import ModuleResponse

router = APIRouter(prefix="/admin", tags=["admin-dashboard"], dependencies=[Depends(require_admin)])


def _days_ago(dt: datetime) -> float:
    return (datetime.now(timezone.utc) - dt).total_seconds() / 86400


def _approved_agent_name(attempts: list[Attempt]) -> str | None:
    for attempt in attempts:
        if attempt.status == AttemptStatus.APPROVED:
            return attempt.agent_name
    return None


def _approved_flag(a: Attempt) -> bool | None:
    if a.status == AttemptStatus.APPROVED:
        return True
    if a.status == AttemptStatus.REJECTED:
        return False
    return None


def _to_client_attempts(attempts: list[Attempt]) -> list[ClientAttempt]:
    return [
        ClientAttempt(
            attempt_id=a.id,
            requirement=a.requirement_text,
            attached_file_name=a.attached_file_name,
            agent_name=a.agent_name,
            approved=_approved_flag(a),
        )
        for a in attempts
    ]


async def _to_client_attempts_with_modules(attempts: list[Attempt]) -> list[ClientAttempt]:
    """Same as _to_client_attempts, plus each attempt's modules (including
    previewHtml) — used only by the client detail modal, see ClientAttempt.
    """
    result = []
    for a in attempts:
        modules = await repository.list_modules_for_attempt(a.id)
        result.append(
            ClientAttempt(
                attempt_id=a.id,
                requirement=a.requirement_text,
                attached_file_name=a.attached_file_name,
                agent_name=a.agent_name,
                approved=_approved_flag(a),
                modules=[
                    ModuleResponse(
                        id=m.id,
                        title=m.title,
                        requirements=[r.requirement_text for r in m.requirements],
                        preview_html=m.preview_html or "",
                    )
                    for m in modules
                ],
            )
        )
    return result


@router.get("/stats", response_model=AdminStatsResponse)
async def get_stats() -> AdminStatsResponse:
    rows = await repository.list_users_with_attempts()
    total = len(rows)
    if total == 0:
        return AdminStatsResponse(
            tried7=0,
            tried30=0,
            tried90=0,
            approved=0,
            approved_pct=0,
            avg_trials=0.0,
            premium=0,
            premium_pct=0,
            total=0,
            chart_days=[],
            recent_activity=[],
        )

    tried7 = sum(1 for u, _ in rows if _days_ago(u.created_at) <= 7)
    tried30 = sum(1 for u, _ in rows if _days_ago(u.created_at) <= 30)
    tried90 = sum(1 for u, _ in rows if _days_ago(u.created_at) <= 90)
    approved = sum(1 for _, attempts in rows if repository.compute_overall_status(attempts) == "approved")
    avg_trials = sum(len(attempts) for _, attempts in rows) / total
    premium = sum(1 for u, _ in rows if u.is_premium)

    now = datetime.now(timezone.utc)
    chart_days = [
        ChartDay(
            label=str((now - timedelta(days=i)).day),
            count=sum(1 for u, _ in rows if int(_days_ago(u.created_at)) == i),
        )
        for i in range(13, -1, -1)
    ]

    recent = sorted(rows, key=lambda r: r[0].updated_at, reverse=True)[:8]
    recent_activity = [
        RecentActivityItem(
            lead_id=u.id,
            email=u.email,
            updated_at=u.updated_at,
            attempts=_to_client_attempts(attempts),
            status=repository.compute_overall_status(attempts),
        )
        for u, attempts in recent
    ]

    return AdminStatsResponse(
        tried7=tried7,
        tried30=tried30,
        tried90=tried90,
        approved=approved,
        approved_pct=round(approved / total * 100),
        avg_trials=round(avg_trials, 1),
        premium=premium,
        premium_pct=round(premium / total * 100),
        total=total,
        chart_days=chart_days,
        recent_activity=recent_activity,
    )


@router.get("/clients", response_model=list[ClientSummary])
async def list_clients(q: str = Query("", description="Filter by email substring")) -> list[ClientSummary]:
    rows = await repository.list_users_with_attempts()
    approved_rows = [(u, a) for u, a in rows if repository.compute_overall_status(a) == "approved"]
    if q:
        approved_rows = [(u, a) for u, a in approved_rows if q.lower() in u.email.lower()]
    approved_rows.sort(key=lambda r: r[0].updated_at, reverse=True)

    return [
        ClientSummary(
            lead_id=u.id,
            email=u.email,
            is_premium=u.is_premium,
            approved_agent_name=_approved_agent_name(attempts),
            updated_at=u.updated_at,
        )
        for u, attempts in approved_rows
    ]


@router.get("/clients/{lead_id}", response_model=ClientDetail)
async def get_client(lead_id: UUID) -> ClientDetail:
    user = await repository.get_user(lead_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Client not found.")

    rows = await repository.list_users_with_attempts()
    attempts = next((a for u, a in rows if u.id == lead_id), [])

    return ClientDetail(
        lead_id=user.id,
        email=user.email,
        created_at=user.created_at,
        updated_at=user.updated_at,
        is_premium=user.is_premium,
        attempts=await _to_client_attempts_with_modules(attempts),
    )
