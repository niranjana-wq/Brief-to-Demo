"""Repository layer — the one place that knows how data is actually stored.

Every function here is the contract routers and the agent pipeline depend
on. Each function opens its own short-lived AsyncSession (SessionLocal())
rather than threading one through every caller via FastAPI's Depends —
routers call these directly with no session parameter, so each repository
call is its own transaction. Module.requirements and User.attempts are
both mapped with lazy="selectin" (see app/models/module.py, user.py), so
reading those relationships off a returned object never needs a second
awaited query.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models.admin import Admin
from app.models.agent_call import AgentCall, AgentCallStatus
from app.models.attempt import Attempt, AttemptStatus
from app.models.category import Category
from app.models.item import Item
from app.models.module import Module, ModuleRequirement
from app.models.user import User


def _touch(entity) -> None:
    entity.updated_at = datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Users / leads
# ---------------------------------------------------------------------------


async def get_user_by_email(email: str) -> User | None:
    async with SessionLocal() as session:
        result = await session.execute(select(User).where(func.lower(User.email) == email.lower()))
        return result.scalar_one_or_none()


async def get_user(user_id: UUID) -> User | None:
    async with SessionLocal() as session:
        return await session.get(User, user_id)


async def get_or_create_user(email: str) -> User:
    async with SessionLocal() as session:
        result = await session.execute(select(User).where(func.lower(User.email) == email.lower()))
        existing = result.scalar_one_or_none()
        if existing:
            return existing
        # attempts=[] initializes the relationship at construction time —
        # a freshly created (not yet queried) instance's collection is
        # otherwise left "not loaded" rather than "empty", which raises
        # DetachedInstanceError the moment anything reads it after this
        # session closes, even though there's genuinely nothing to load.
        user = User(email=email, attempts=[])
        session.add(user)
        await session.commit()
        return user


async def list_users_with_attempts() -> list[tuple[User, list[Attempt]]]:
    async with SessionLocal() as session:
        result = await session.execute(select(User))
        users = result.scalars().all()
        return [(u, list(u.attempts)) for u in users]


async def count_attempts_for_user(user_id: UUID) -> int:
    async with SessionLocal() as session:
        result = await session.execute(select(func.count()).select_from(Attempt).where(Attempt.user_id == user_id))
        return result.scalar_one()


async def list_attempts_for_user(user_id: UUID) -> list[Attempt]:
    async with SessionLocal() as session:
        result = await session.execute(
            select(Attempt).where(Attempt.user_id == user_id).order_by(Attempt.created_at)
        )
        return list(result.scalars().all())


async def get_trials_used(user_id: UUID) -> int:
    """The number that drives the 3-trial cap everywhere it's shown/enforced:
    one full requirement submission (an Attempt row) plus one per screen
    edit (User.extra_trials_used) — see increment_extra_trial().
    """
    async with SessionLocal() as session:
        attempts_count = (
            await session.execute(select(func.count()).select_from(Attempt).where(Attempt.user_id == user_id))
        ).scalar_one()
        user = await session.get(User, user_id)
        return attempts_count + (user.extra_trials_used if user else 0)


async def increment_extra_trial(user_id: UUID) -> None:
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        user.extra_trials_used += 1
        _touch(user)
        await session.commit()


def compute_overall_status(attempts: list[Attempt]) -> str:
    """Mirrors the frontend's overallStatus() / the schema's
    user_overall_status view — kept here so both the stats and clients
    endpoints agree on one definition.
    """
    if any(a.status == AttemptStatus.APPROVED for a in attempts):
        return "approved"
    if len(attempts) >= 3 and all(a.status == AttemptStatus.REJECTED for a in attempts):
        return "rejected"
    return "pending"


# ---------------------------------------------------------------------------
# Attempts
# ---------------------------------------------------------------------------


async def create_attempt(
    user_id: UUID,
    requirement_text: str,
    attached_file_name: str | None = None,
    attached_file_url: str | None = None,
) -> Attempt:
    async with SessionLocal() as session:
        attempt = Attempt(
            user_id=user_id,
            requirement_text=requirement_text,
            attached_file_name=attached_file_name,
            attached_file_url=attached_file_url,
        )
        session.add(attempt)
        await session.commit()
        return attempt


async def get_attempt(attempt_id: UUID) -> Attempt | None:
    async with SessionLocal() as session:
        return await session.get(Attempt, attempt_id)


async def update_attempt_spec(
    attempt_id: UUID,
    *,
    agent_name: str,
    agent_tagline: str,
    input_label: str,
    eval_overall: float,
    eval_coverage: int,
    eval_confidence: int,
    eval_completeness: int,
    generation_ms: int,
) -> Attempt:
    async with SessionLocal() as session:
        attempt = await session.get(Attempt, attempt_id)
        attempt.agent_name = agent_name
        attempt.agent_tagline = agent_tagline
        attempt.input_label = input_label
        attempt.eval_overall = eval_overall
        attempt.eval_coverage = eval_coverage
        attempt.eval_confidence = eval_confidence
        attempt.eval_completeness = eval_completeness
        attempt.generation_ms = generation_ms
        _touch(attempt)
        await session.commit()
        return attempt


async def set_attempt_status(attempt_id: UUID, status: AttemptStatus) -> Attempt:
    async with SessionLocal() as session:
        attempt = await session.get(Attempt, attempt_id)
        attempt.status = status
        _touch(attempt)
        await session.commit()
        return attempt


# ---------------------------------------------------------------------------
# Modules & requirements
# ---------------------------------------------------------------------------


async def create_module(attempt_id: UUID, title: str, order_index: int) -> Module:
    async with SessionLocal() as session:
        # requirements=[] initializes the relationship at construction —
        # see the matching note in get_or_create_user(); every caller
        # (schemas, the pipeline) reads m.requirements right after this.
        module = Module(attempt_id=attempt_id, title=title, order_index=order_index, requirements=[])
        session.add(module)
        await session.commit()
        return module


async def set_module_preview_html(module_id: UUID, html: str) -> Module:
    async with SessionLocal() as session:
        module = await session.get(Module, module_id)
        module.preview_html = html
        await session.commit()
        return module


async def add_requirement(module_id: UUID, text: str, order_index: int | None = None) -> ModuleRequirement:
    async with SessionLocal() as session:
        module = await session.get(Module, module_id)
        idx = order_index if order_index is not None else len(module.requirements)
        req = ModuleRequirement(module_id=module_id, requirement_text=text, order_index=idx)
        module.requirements.append(req)
        await session.commit()
        return req


async def update_requirement(module_id: UUID, requirement_id: UUID, text: str) -> ModuleRequirement:
    """Edits the text in place and flags is_client_edited=True — we never
    silently overwrite the signal that a human touched this line.
    """
    async with SessionLocal() as session:
        module = await session.get(Module, module_id)
        for req in module.requirements:
            if req.id == requirement_id:
                req.requirement_text = text
                req.is_client_edited = True
                req.updated_at = datetime.now(timezone.utc)
                await session.commit()
                return req
        raise KeyError(f"Requirement {requirement_id} not found on module {module_id}")


async def delete_requirement(module_id: UUID, requirement_id: UUID) -> None:
    async with SessionLocal() as session:
        module = await session.get(Module, module_id)
        module.requirements = [r for r in module.requirements if r.id != requirement_id]
        await session.commit()


async def replace_requirements(module_id: UUID, texts: list[str]) -> Module:
    """Wholesale replace of a module's requirement lines, for the demo
    dashboard's "confirm modules" step: the client edits requirements
    locally (add/update/remove, by position) without a network call per
    keystroke, then syncs the final list once per module here. Every line
    is marked is_client_edited=True — this endpoint only fires when the
    client has actually reviewed/confirmed the module, whether or not any
    individual line's text actually changed.
    """
    async with SessionLocal() as session:
        module = await session.get(Module, module_id)
        module.requirements = [
            ModuleRequirement(module_id=module_id, requirement_text=text, order_index=i, is_client_edited=True)
            for i, text in enumerate(texts)
        ]
        await session.commit()
        return module


async def list_modules_for_attempt(attempt_id: UUID) -> list[Module]:
    async with SessionLocal() as session:
        result = await session.execute(
            select(Module).where(Module.attempt_id == attempt_id).order_by(Module.order_index)
        )
        return list(result.scalars().all())


async def get_module(module_id: UUID) -> Module | None:
    async with SessionLocal() as session:
        return await session.get(Module, module_id)


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


async def create_category(
    attempt_id: UUID,
    name: str,
    description: str | None,
    color: str | None,
    order_index: int,
) -> Category:
    async with SessionLocal() as session:
        category = Category(
            attempt_id=attempt_id,
            name=name,
            description=description,
            color=color,
            order_index=order_index,
        )
        session.add(category)
        await session.commit()
        return category


async def list_categories_for_attempt(attempt_id: UUID) -> list[Category]:
    async with SessionLocal() as session:
        result = await session.execute(
            select(Category).where(Category.attempt_id == attempt_id).order_by(Category.order_index)
        )
        return list(result.scalars().all())


# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------


async def create_item(
    attempt_id: UUID,
    module_id: UUID | None,
    category_id: UUID | None,
    title: str,
    content: str,
    confidence: int,
    reasoning: str | None,
    order_index: int,
) -> Item:
    async with SessionLocal() as session:
        item = Item(
            attempt_id=attempt_id,
            module_id=module_id,
            category_id=category_id,
            title=title,
            content=content,
            confidence=confidence,
            reasoning=reasoning,
            order_index=order_index,
        )
        session.add(item)
        await session.commit()
        return item


async def list_items_for_attempt(attempt_id: UUID) -> list[Item]:
    async with SessionLocal() as session:
        result = await session.execute(
            select(Item).where(Item.attempt_id == attempt_id).order_by(Item.order_index)
        )
        return list(result.scalars().all())


# ---------------------------------------------------------------------------
# Agent calls (observability)
# ---------------------------------------------------------------------------


async def log_agent_call(
    attempt_id: UUID,
    agent_name: str,
    status: AgentCallStatus,
    latency_ms: int | None = None,
    error_message: str | None = None,
    tokens_used: int | None = None,
) -> AgentCall:
    async with SessionLocal() as session:
        call = AgentCall(
            attempt_id=attempt_id,
            agent_name=agent_name,
            status=status,
            latency_ms=latency_ms,
            error_message=error_message,
            tokens_used=tokens_used,
        )
        session.add(call)
        await session.commit()
        return call


async def list_agent_calls_for_attempt(attempt_id: UUID) -> list[AgentCall]:
    async with SessionLocal() as session:
        result = await session.execute(
            select(AgentCall).where(AgentCall.attempt_id == attempt_id).order_by(AgentCall.created_at)
        )
        return list(result.scalars().all())


# ---------------------------------------------------------------------------
# Admins
# ---------------------------------------------------------------------------


async def get_admin_by_email(email: str) -> Admin | None:
    async with SessionLocal() as session:
        result = await session.execute(select(Admin).where(func.lower(Admin.email) == email.lower()))
        return result.scalar_one_or_none()


async def create_admin(email: str, password_hash: str) -> Admin:
    async with SessionLocal() as session:
        admin = Admin(email=email, password_hash=password_hash)
        session.add(admin)
        await session.commit()
        return admin


async def touch_admin_login(admin_id: UUID) -> None:
    async with SessionLocal() as session:
        admin = await session.get(Admin, admin_id)
        if admin:
            admin.last_login_at = datetime.now(timezone.utc)
            await session.commit()
