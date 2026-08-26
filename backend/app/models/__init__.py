"""Import every ORM model so each one registers on Base's mapper registry.

Needed before Base.metadata is used for anything that has to see every
table — Alembic autogenerate in particular, since alembic/env.py only
imports Base, not each individual model module.
"""

from app.models.admin import Admin
from app.models.agent_call import AgentCall, AgentCallStatus
from app.models.attempt import Attempt, AttemptStatus
from app.models.category import Category
from app.models.item import Item
from app.models.module import Module, ModuleRequirement
from app.models.user import User

__all__ = [
    "Admin",
    "AgentCall",
    "AgentCallStatus",
    "Attempt",
    "AttemptStatus",
    "Category",
    "Item",
    "Module",
    "ModuleRequirement",
    "User",
]
