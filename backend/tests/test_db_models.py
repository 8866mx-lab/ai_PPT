"""Database initialization script tests."""

from __future__ import annotations

import pytest
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncEngine


@pytest.mark.asyncio
async def test_models_define_expected_tables(test_engine: AsyncEngine) -> None:
    async with test_engine.connect() as conn:
        table_names = await conn.run_sync(
            lambda sync_conn: inspect(sync_conn).get_table_names()
        )

    expected = {
        "tasks",
        "messages",
        "outline_pages",
        "slides",
        "evidence_sources",
        "uploaded_files",
        "plan_steps",
        "task_artifacts",
        "settings",
    }
    assert expected.issubset(set(table_names))
