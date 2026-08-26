"""Async SQLAlchemy engine/session. repository.py opens a short-lived
SessionLocal() per call rather than using get_session() as a FastAPI
Depends — routers call repository functions directly with no session
threaded through them, so each repository function owns its own
transaction instead. get_session() is kept for anything that later wants
proper per-request session injection.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

_settings = get_settings()
_db_url, _connect_args = _settings.sqlalchemy_database_url_and_connect_args()

engine = create_async_engine(_db_url, echo=False, future=True, connect_args=_connect_args)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session
