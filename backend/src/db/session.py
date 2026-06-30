"""Async database session management based on pycore template."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from pycore.core.logger import get_logger
from src.core.config import BACKEND_DIR, get_app_settings
from src.db.models import Base

logger = get_logger()


def resolve_database_url(raw_url: str, base_dir: Path = BACKEND_DIR) -> str:
    """Resolve SQLite relative paths to absolute paths and ensure parent dirs exist."""
    prefix = "sqlite+aiosqlite:///"
    if not raw_url.startswith(prefix):
        return raw_url

    db_path = Path(raw_url[len(prefix) :])
    if not db_path.is_absolute():
        db_path = (base_dir / db_path).resolve()

    db_path.parent.mkdir(parents=True, exist_ok=True)
    return f"{prefix}{db_path.as_posix()}"


_settings = get_app_settings()
DATABASE_URL = resolve_database_url(_settings.database_url)

engine = create_async_engine(
    DATABASE_URL,
    echo=_settings.debug,
    future=True,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_timeout=60,
)

async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session for FastAPI dependency injection."""
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """Context manager wrapper around a database session."""
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db() -> None:
    """Create all ORM tables and apply lightweight migrations."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    from src.db.migrate import run_sqlite_migrations

    run_sqlite_migrations()
    logger.info("Database initialized", db_url=DATABASE_URL)


async def close_db() -> None:
    """Dispose database engine connections."""
    await engine.dispose()
    logger.info("Database connection closed")
