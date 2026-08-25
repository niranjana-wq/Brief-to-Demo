"""Async SQLAlchemy engine/session scaffolding.

Not wired into any repository function yet — see repository.py, which
currently reads and writes through the in-memory store in memory_store.py.
This module exists so the swap to a real Postgres-backed repository is
mechanical: implement the same function signatures using an AsyncSession
pulled from get_session() instead of the in-memory dicts.

Creating the engine here is safe even without a running Postgres instance —
SQLAlchemy engines are lazy and don't connect until first used.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

_settings = get_settings()

engine = create_async_engine(_settings.database_url, echo=False, future=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session
