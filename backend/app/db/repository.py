"""Repository layer — the one place that knows how data is actually stored.

Every function here is the contract routers and the agent pipeline depend
on. Right now they operate on the in-memory store in memory_store.py;
swapping to real Postgres + SQLAlchemy later means reimplementing these
same async function signatures against an AsyncSession, not touching any
caller.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from app.db.memory_store import get_store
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
    store = get_store()
    user_id = store.users_by_email.get(email.lower())
    return store.users.get(user_id) if user_id else None


async def get_user(user_id: UUID) -> User | None:
    return get_store().users.get(user_id)


async def get_or_create_user(email: str) -> User:
    store = get_store()
    existing = await get_user_by_email(email)
    if existing:
        return existing
    user = User(email=email)
    store.users[user.id] = user
    store.users_by_email[email.lower()] = user.id
    store.attempts_by_user[user.id] = []
    return user


async def list_users_with_attempts() -> list[tuple[User, list[Attempt]]]:
    store = get_store()
    return [
        (user, [store.attempts[aid] for aid in store.attempts_by_user.get(user.id, [])])
        for user in store.users.values()
    ]


async def count_attempts_for_user(user_id: UUID) -> int:
    store = get_store()
    return len(store.attempts_by_user.get(user_id, []))


async def list_attempts_for_user(user_id: UUID) -> list[Attempt]:
    store = get_store()
    return [store.attempts[aid] for aid in store.attempts_by_user.get(user_id, [])]


async def get_trials_used(user_id: UUID) -> int:
    """The number that drives the 3-trial cap everywhere it's shown/enforced:
    one full requirement submission (an Attempt row) plus one per screen
    edit (User.extra_trials_used) — see increment_extra_trial().
    """
    store = get_store()
    attempts_count = len(store.attempts_by_user.get(user_id, []))
    user = store.users.get(user_id)
    return attempts_count + (user.extra_trials_used if user else 0)


async def increment_extra_trial(user_id: UUID) -> None:
    store = get_store()
    user = store.users[user_id]
    user.extra_trials_used += 1
    _touch(user)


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
    store = get_store()
    attempt = Attempt(
        user_id=user_id,
        requirement_text=requirement_text,
        attached_file_name=attached_file_name,
        attached_file_url=attached_file_url,
    )
    store.attempts[attempt.id] = attempt
    store.attempts_by_user.setdefault(user_id, []).append(attempt.id)
    store.modules_by_attempt[attempt.id] = []
    store.categories_by_attempt[attempt.id] = []
    store.items_by_attempt[attempt.id] = []
    return attempt


async def get_attempt(attempt_id: UUID) -> Attempt | None:
    return get_store().attempts.get(attempt_id)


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
    attempt = get_store().attempts[attempt_id]
    attempt.agent_name = agent_name
    attempt.agent_tagline = agent_tagline
    attempt.input_label = input_label
    attempt.eval_overall = eval_overall
    attempt.eval_coverage = eval_coverage
    attempt.eval_confidence = eval_confidence
    attempt.eval_completeness = eval_completeness
    attempt.generation_ms = generation_ms
    _touch(attempt)
    return attempt


async def set_attempt_status(attempt_id: UUID, status: AttemptStatus) -> Attempt:
    attempt = get_store().attempts[attempt_id]
    attempt.status = status
    _touch(attempt)
    return attempt


# ---------------------------------------------------------------------------
# Modules & requirements
# ---------------------------------------------------------------------------


async def create_module(attempt_id: UUID, title: str, order_index: int) -> Module:
    store = get_store()
    module = Module(attempt_id=attempt_id, title=title, order_index=order_index)
    store.modules[module.id] = module
    store.modules_by_attempt.setdefault(attempt_id, []).append(module.id)
    return module


async def set_module_preview_html(module_id: UUID, html: str) -> Module:
    module = get_store().modules[module_id]
    module.preview_html = html
    return module


async def add_requirement(module_id: UUID, text: str, order_index: int | None = None) -> ModuleRequirement:
    module = get_store().modules[module_id]
    idx = order_index if order_index is not None else len(module.requirements)
    req = ModuleRequirement(module_id=module_id, requirement_text=text, order_index=idx)
    module.requirements.append(req)
    return req


async def update_requirement(module_id: UUID, requirement_id: UUID, text: str) -> ModuleRequirement:
    """Edits the text in place and flags is_client_edited=True — we never
    silently overwrite the signal that a human touched this line.
    """
    module = get_store().modules[module_id]
    for req in module.requirements:
        if req.id == requirement_id:
            req.requirement_text = text
            req.is_client_edited = True
            req.updated_at = datetime.now(timezone.utc)
            return req
    raise KeyError(f"Requirement {requirement_id} not found on module {module_id}")


async def delete_requirement(module_id: UUID, requirement_id: UUID) -> None:
    module = get_store().modules[module_id]
    module.requirements = [r for r in module.requirements if r.id != requirement_id]


async def replace_requirements(module_id: UUID, texts: list[str]) -> Module:
    """Wholesale replace of a module's requirement lines, for the demo
    dashboard's "confirm modules" step: the client edits requirements
    locally (add/update/remove, by position) without a network call per
    keystroke, then syncs the final list once per module here. Every line
    is marked is_client_edited=True — this endpoint only fires when the
    client has actually reviewed/confirmed the module, whether or not any
    individual line's text actually changed.
    """
    module = get_store().modules[module_id]
    module.requirements = [
        ModuleRequirement(module_id=module_id, requirement_text=text, order_index=i, is_client_edited=True)
        for i, text in enumerate(texts)
    ]
    return module


async def list_modules_for_attempt(attempt_id: UUID) -> list[Module]:
    store = get_store()
    ids = store.modules_by_attempt.get(attempt_id, [])
    return [store.modules[i] for i in ids]


async def get_module(module_id: UUID) -> Module | None:
    return get_store().modules.get(module_id)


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
    store = get_store()
    category = Category(
        attempt_id=attempt_id,
        name=name,
        description=description,
        color=color,
        order_index=order_index,
    )
    store.categories[category.id] = category
    store.categories_by_attempt.setdefault(attempt_id, []).append(category.id)
    return category


async def list_categories_for_attempt(attempt_id: UUID) -> list[Category]:
    store = get_store()
    ids = store.categories_by_attempt.get(attempt_id, [])
    return [store.categories[i] for i in ids]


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
    store = get_store()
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
    store.items[item.id] = item
    store.items_by_attempt.setdefault(attempt_id, []).append(item.id)
    return item


async def list_items_for_attempt(attempt_id: UUID) -> list[Item]:
    store = get_store()
    ids = store.items_by_attempt.get(attempt_id, [])
    return [store.items[i] for i in ids]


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
    store = get_store()
    call = AgentCall(
        attempt_id=attempt_id,
        agent_name=agent_name,
        status=status,
        latency_ms=latency_ms,
        error_message=error_message,
        tokens_used=tokens_used,
    )
    store.agent_calls.append(call)
    return call


async def list_agent_calls_for_attempt(attempt_id: UUID) -> list[AgentCall]:
    store = get_store()
    return [c for c in store.agent_calls if c.attempt_id == attempt_id]


# ---------------------------------------------------------------------------
# Admins
# ---------------------------------------------------------------------------


async def get_admin_by_email(email: str) -> Admin | None:
    store = get_store()
    admin_id = store.admins_by_email.get(email.lower())
    return store.admins.get(admin_id) if admin_id else None


async def create_admin(email: str, password_hash: str) -> Admin:
    store = get_store()
    admin = Admin(email=email, password_hash=password_hash)
    store.admins[admin.id] = admin
    store.admins_by_email[email.lower()] = admin.id
    return admin


async def touch_admin_login(admin_id: UUID) -> None:
    store = get_store()
    admin = store.admins.get(admin_id)
    if admin:
        admin.last_login_at = datetime.now(timezone.utc)
