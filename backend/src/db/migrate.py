"""Lightweight SQLite schema migrations for MVP."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from pycore.core.logger import get_logger
from src.core.config import get_app_settings
from src.db.session import resolve_database_url

logger = get_logger()


def _sqlite_path() -> Path | None:
    url = resolve_database_url(get_app_settings().database_url)
    prefix = "sqlite+aiosqlite:///"
    if not url.startswith(prefix):
        return None
    return Path(url[len(prefix) :])


def run_sqlite_migrations() -> None:
    """Apply additive SQLite migrations idempotently."""
    db_path = _sqlite_path()
    if db_path is None or not db_path.exists():
        return

    conn = sqlite3.connect(db_path)
    try:
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(uploaded_files)").fetchall()
        }
        if "created_at" not in columns:
            conn.execute(
                "ALTER TABLE uploaded_files "
                "ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP"
            )
            conn.commit()
            logger.info("Migrated uploaded_files.created_at", db_path=str(db_path))
    finally:
        conn.close()
