"""Placeholder persistence: everything lives in process memory and is lost
on restart. This is the one file that changes when the real Postgres
schema is migrated — repository.py's function signatures are the contract
routers and the agent pipeline depend on; only the storage underneath them
needs to change from these dicts to real SQLAlchemy queries.
"""

from __future__ import annotations

from uuid import UUID

from app.models.admin import Admin
from app.models.agent_call import AgentCall
from app.models.attempt import Attempt
from app.models.category import Category
from app.models.item import Item
from app.models.module import Module
from app.models.user import User


class InMemoryStore:
    def __init__(self) -> None:
        self.users: dict[UUID, User] = {}
        self.users_by_email: dict[str, UUID] = {}

        self.admins: dict[UUID, Admin] = {}
        self.admins_by_email: dict[str, UUID] = {}

        self.attempts: dict[UUID, Attempt] = {}
        self.attempts_by_user: dict[UUID, list[UUID]] = {}

        self.modules: dict[UUID, Module] = {}
        self.modules_by_attempt: dict[UUID, list[UUID]] = {}

        self.categories: dict[UUID, Category] = {}
        self.categories_by_attempt: dict[UUID, list[UUID]] = {}

        self.items: dict[UUID, Item] = {}
        self.items_by_attempt: dict[UUID, list[UUID]] = {}

        self.agent_calls: list[AgentCall] = []


_store: InMemoryStore | None = None


def get_store() -> InMemoryStore:
    global _store
    if _store is None:
        _store = InMemoryStore()
    return _store
