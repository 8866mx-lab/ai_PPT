"""FastAPI dependency injection based on pycore template."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import AppSettings, get_app_settings
from src.db.session import get_db as _get_db


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Provide a database session from the project runtime database."""
    async for session in _get_db():
        yield session


def get_settings() -> AppSettings:
    """Provide application settings loaded from backend/.env."""
    return get_app_settings()
