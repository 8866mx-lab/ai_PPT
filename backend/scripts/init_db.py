"""Initialize SQLite schema and seed default settings."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from sqlalchemy import select

from src.core.config import BACKEND_DIR, init_config
from src.db.models import Settings
from src.db.migrate import run_sqlite_migrations
from src.db.session import async_session_maker, init_db

UPLOADS_DIR = BACKEND_DIR / "uploads"


async def seed_default_settings() -> None:
    """Insert one default settings row when the table is empty."""
    async with async_session_maker() as session:
        result = await session.execute(select(Settings).limit(1))
        existing = result.scalar_one_or_none()
        if existing is not None:
            return

        session.add(
            Settings(
                llm_provider="kimi",
                llm_base_url="https://api.moonshot.cn/v1",
                llm_model="kimi-k2.5",
                llm_api_key="",
                image_provider="doubao",
                image_model="",
                image_api_key="",
                search_api_key="",
            )
        )
        await session.commit()


async def main() -> None:
    init_config()
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    await init_db()
    run_sqlite_migrations()
    await seed_default_settings()
    print(f"Database initialized at {BACKEND_DIR / 'data'}")


if __name__ == "__main__":
    asyncio.run(main())
