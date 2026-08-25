"""Declarative base for future SQLAlchemy ORM models.

Nothing binds to this yet. Routers currently read/write through the
in-memory store in memory_store.py via repository.py. Once real models are
added under app/models/ (mapped to the finalized schema.sql), they inherit
from this Base and repository.py's functions get reimplemented against an
AsyncSession pulled from session.py — the function signatures are the
contract, so callers (routers, the agent pipeline) don't change.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
