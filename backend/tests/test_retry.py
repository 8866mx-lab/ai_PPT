"""Tests for user retry target resolution."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from src.db.models import Task
from src.workflow.orchestrator import retry_failed_stage
from src.workflow.retry import resolve_retry_target
from src.workflow.stages import TaskStage


@pytest.mark.asyncio
async def test_resolve_retry_target_theme_error(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(
            title="t",
            current_stage=TaskStage.FAILED_RETRYABLE.value,
            status="failed",
            outline_version=1,
            last_error={"message": "没有确认的主题不能批量生成页面"},
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)

        stage, patch = await resolve_retry_target(session, task.id, task)
        assert stage == TaskStage.OUTLINE_CONFIRMED
        assert patch.get("awaiting_outline_confirm") is False


@pytest.mark.asyncio
async def test_retry_failed_stage_resumes_slide_planning(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(
            title="retry-gate",
            current_stage=TaskStage.FAILED_RETRYABLE.value,
            status="failed",
            last_error={"message": "没有确认的主题不能批量生成页面"},
            outline_version=1,
            theme_version=1,
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)

        ok, err = await retry_failed_stage(session, task.id)
        assert ok is True, err
        await session.refresh(task)
        assert task.current_stage == TaskStage.SLIDE_PLANNING.value
