"""Lightweight SQLite schema migrations for MVP."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from pycore.core.logger import get_logger
from src.core.config import get_app_settings
from src.db.session import resolve_database_url
from src.workflow.stages import LEGACY_STATUS_TO_STAGE, legacy_status_for_stage

logger = get_logger()

_TASK_WORKFLOW_COLUMNS: dict[str, str] = {
    "current_stage": "VARCHAR(64) DEFAULT 'INIT'",
    "progress": "REAL DEFAULT 0.0",
    "stage_progress": "JSON",
    "brief_version": "INTEGER DEFAULT 0",
    "outline_version": "INTEGER DEFAULT 0",
    "theme_version": "INTEGER DEFAULT 0",
    "deck_version": "INTEGER DEFAULT 0",
    "active_run_id": "VARCHAR(36)",
    "revision": "INTEGER DEFAULT 1",
    "retry_count": "INTEGER DEFAULT 0",
    "cancel_requested": "BOOLEAN DEFAULT 0",
    "research_skipped": "BOOLEAN DEFAULT 0",
    "last_error": "JSON",
    "last_event_sequence": "INTEGER DEFAULT 0",
    "lease_owner": "VARCHAR(64)",
    "lease_expires_at": "DATETIME",
    "running_stage": "VARCHAR(64)",
    "paused": "BOOLEAN DEFAULT 0",
}


def _sqlite_path() -> Path | None:
    url = resolve_database_url(get_app_settings().database_url)
    prefix = "sqlite+aiosqlite:///"
    if not url.startswith(prefix):
        return None
    return Path(url[len(prefix) :])


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _migrate_tasks_workflow(conn: sqlite3.Connection) -> None:
    columns = _table_columns(conn, "tasks")
    for name, ddl in _TASK_WORKFLOW_COLUMNS.items():
        if name not in columns:
            conn.execute(f"ALTER TABLE tasks ADD COLUMN {name} {ddl}")
            logger.info("Migrated tasks column", column=name)

    # Backfill current_stage from legacy status
    rows = conn.execute("SELECT id, status, current_stage FROM tasks").fetchall()
    for task_id, status, current_stage in rows:
        if current_stage and current_stage not in ("", "created") and len(current_stage) > 3:
            continue
        legacy = status or "created"
        stage = LEGACY_STATUS_TO_STAGE.get(legacy, LEGACY_STATUS_TO_STAGE["created"])
        new_status = legacy_status_for_stage(stage)
        conn.execute(
            "UPDATE tasks SET current_stage = ?, status = ? WHERE id = ?",
            (stage.value, new_status, task_id),
        )
    conn.commit()


def _ensure_task_artifacts_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS task_artifacts (
            id VARCHAR(36) PRIMARY KEY,
            task_id VARCHAR(36) NOT NULL,
            artifact_type VARCHAR(32) NOT NULL,
            version INTEGER DEFAULT 1,
            slide_index INTEGER,
            payload_ref JSON,
            confirmed BOOLEAN DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_task_artifacts_task_id ON task_artifacts (task_id)"
    )
    conn.commit()


def _ensure_task_events_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS task_events (
            id VARCHAR(36) PRIMARY KEY,
            task_id VARCHAR(36) NOT NULL,
            run_id VARCHAR(36),
            sequence INTEGER NOT NULL,
            stage VARCHAR(64) DEFAULT '',
            type VARCHAR(64) NOT NULL,
            label VARCHAR(255) DEFAULT '',
            progress REAL,
            public_payload JSON,
            idempotency_key VARCHAR(128) UNIQUE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_task_events_task_id ON task_events (task_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_task_events_sequence ON task_events (task_id, sequence)"
    )
    conn.commit()


def _ensure_task_checkpoints_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS task_checkpoints (
            id VARCHAR(36) PRIMARY KEY,
            task_id VARCHAR(36) NOT NULL,
            stage VARCHAR(64) NOT NULL,
            revision INTEGER DEFAULT 1,
            artifact_refs JSON,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_task_checkpoints_task_id ON task_checkpoints (task_id)"
    )
    conn.commit()


def _ensure_workflow_runs_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS workflow_runs (
            id VARCHAR(36) PRIMARY KEY,
            task_id VARCHAR(36) NOT NULL,
            run_id VARCHAR(36) NOT NULL,
            stage VARCHAR(64) NOT NULL,
            idempotency_key VARCHAR(128) UNIQUE NOT NULL,
            status VARCHAR(16) DEFAULT 'running',
            started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            completed_at DATETIME,
            error JSON,
            FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS ix_workflow_runs_task_id ON workflow_runs (task_id)"
    )
    conn.commit()


def run_sqlite_migrations() -> None:
    """Apply additive SQLite migrations idempotently."""
    db_path = _sqlite_path()
    if db_path is None or not db_path.exists():
        return

    conn = sqlite3.connect(db_path)
    try:
        columns = _table_columns(conn, "uploaded_files")
        if "created_at" not in columns:
            conn.execute(
                "ALTER TABLE uploaded_files "
                "ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP"
            )
            conn.commit()
            logger.info("Migrated uploaded_files.created_at", db_path=str(db_path))

        _migrate_tasks_workflow(conn)
        _ensure_task_artifacts_table(conn)
        _ensure_task_events_table(conn)
        _ensure_task_checkpoints_table(conn)
        _ensure_workflow_runs_table(conn)
    finally:
        conn.close()
