"""Workflow state machine tests."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from src.db.models import Task
from src.workflow.service import ensure_task_stage_migrated, transition_task
from src.workflow.stages import LEGACY_STATUS_TO_STAGE, TaskStage, parse_stage
from src.workflow.transitions import TransitionContext, is_transition_allowed


@pytest.mark.asyncio
async def test_legal_transition_init_to_intent_parsed(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="legal")
        session.add(task)
        await session.commit()
        await session.refresh(task)

        result = await transition_task(session, task.id, TaskStage.INTENT_PARSED)
        assert result.ok
        assert result.snapshot is not None
        assert result.snapshot.current_stage == TaskStage.INTENT_PARSED.value


@pytest.mark.asyncio
async def test_illegal_transition_init_to_done(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="illegal")
        session.add(task)
        await session.commit()
        await session.refresh(task)

        result = await transition_task(session, task.id, TaskStage.DONE)
        assert not result.ok
        assert result.error is not None
        assert result.error.code == "INVALID_TRANSITION"


@pytest.mark.asyncio
async def test_idempotent_transition(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="idem", current_stage=TaskStage.CLARIFYING.value, status="clarifying")
        session.add(task)
        await session.commit()
        await session.refresh(task)
        rev_before = task.revision

        result = await transition_task(session, task.id, TaskStage.CLARIFYING)
        assert result.ok
        assert result.idempotent
        await session.refresh(task)
        assert task.revision == rev_before


@pytest.mark.asyncio
async def test_cancelled_task_blocked(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="cancelled", current_stage=TaskStage.CANCELLED.value, status="failed")
        session.add(task)
        await session.commit()
        await session.refresh(task)

        result = await transition_task(session, task.id, TaskStage.INTENT_PARSED)
        assert not result.ok
        assert result.error is not None
        assert result.error.code == "TASK_CANCELLED"


@pytest.mark.asyncio
async def test_done_locked_from_execution(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(
            title="done",
            current_stage=TaskStage.DONE.value,
            status="completed",
            theme_version=1,
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)

        result = await transition_task(session, task.id, TaskStage.SLIDE_PLANNING)
        assert not result.ok
        assert result.error is not None
        assert result.error.code == "TASK_DONE_LOCKED"


@pytest.mark.asyncio
async def test_outline_guard_blocks_theme(test_engine: AsyncEngine) -> None:
    err = is_transition_allowed(
        TaskStage.OUTLINE_GENERATED,
        TaskStage.THEME_DRAFTED,
        TransitionContext(outline_confirmed=False, outline_version=0),
    )
    assert err is not None
    assert err.code == "OUTLINE_NOT_CONFIRMED"


@pytest.mark.asyncio
async def test_theme_guard_blocks_slide_planning(test_engine: AsyncEngine) -> None:
    err = is_transition_allowed(
        TaskStage.STYLE_CONFIRMED,
        TaskStage.SLIDE_PLANNING,
        TransitionContext(
            outline_confirmed=True,
            outline_version=1,
            theme_confirmed=False,
            theme_version=0,
        ),
    )
    assert err is not None
    assert err.code == "THEME_NOT_CONFIRMED"


@pytest.mark.asyncio
async def test_research_skip_path(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(
            title="skip",
            current_stage=TaskStage.REQUIREMENT_CONFIRMED.value,
            status="planning",
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)

        bad = await transition_task(session, task.id, TaskStage.EVIDENCE_READY)
        assert not bad.ok
        assert bad.error is not None
        assert bad.error.code == "RESEARCH_SKIP_REQUIRED"

        good = await transition_task(
            session,
            task.id,
            TaskStage.EVIDENCE_READY,
            set_research_skipped=True,
            context=TransitionContext(research_skipped=True),
        )
        assert good.ok
        assert good.snapshot is not None
        assert good.snapshot.research_skipped is True


@pytest.mark.asyncio
async def test_failed_retryable_user_retry(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(
            title="retry",
            current_stage=TaskStage.FAILED_RETRYABLE.value,
            status="failed",
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)

        result = await transition_task(
            session,
            task.id,
            TaskStage.INIT,
            context=TransitionContext(is_user_retry=True),
        )
        assert result.ok


@pytest.mark.asyncio
async def test_failed_retryable_user_retry_resume_theme_gate(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(
            title="retry-theme",
            current_stage=TaskStage.FAILED_RETRYABLE.value,
            status="failed",
            theme_version=1,
            outline_version=1,
            last_error={"code": "THEME_NOT_CONFIRMED", "message": "没有确认的主题不能批量生成页面"},
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)

        result = await transition_task(
            session,
            task.id,
            TaskStage.THEME_DRAFTED,
            context=TransitionContext(is_user_retry=True),
            stage_progress_patch={
                "awaiting_theme_confirm": True,
                "message": "主题样页已生成，请确认后继续",
            },
            last_error=None,
        )
        assert result.ok
        assert result.snapshot is not None
        assert result.snapshot.current_stage == TaskStage.THEME_DRAFTED.value
        assert result.snapshot.stage_progress.get("awaiting_theme_confirm") is True


def test_failed_retryable_resume_theme_allowed_transition() -> None:
    err = is_transition_allowed(
        TaskStage.FAILED_RETRYABLE,
        TaskStage.THEME_DRAFTED,
        TransitionContext(is_user_retry=True),
    )
    assert err is None


@pytest.mark.asyncio
async def test_automatic_retry_only_from_failed_retryable() -> None:
    err = is_transition_allowed(
        TaskStage.INIT,
        TaskStage.INTENT_PARSED,
        TransitionContext(is_automatic_retry=True),
    )
    assert err is not None
    assert err.code == "RETRY_NOT_ALLOWED"


@pytest.mark.asyncio
async def test_legacy_status_migration(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="legacy", status="awaiting_outline_confirm")
        session.add(task)
        await session.commit()
        await session.refresh(task)

        stage = await ensure_task_stage_migrated(session, task)
        assert stage == TaskStage.OUTLINE_GENERATED
        await session.commit()
        await session.refresh(task)
        assert task.current_stage == TaskStage.OUTLINE_GENERATED.value


def test_legacy_status_map_covers_all_old_statuses() -> None:
    expected = {
        "created",
        "understanding",
        "clarifying",
        "planning",
        "collecting",
        "summarizing",
        "outlining",
        "awaiting_outline_confirm",
        "slide_planning",
        "asset_matching",
        "generating_html",
        "verifying",
        "completed",
        "regenerating",
        "failed",
    }
    assert set(LEGACY_STATUS_TO_STAGE.keys()) == expected


def test_parse_stage_accepts_legacy_and_new() -> None:
    assert parse_stage("created") == TaskStage.INIT
    assert parse_stage("OUTLINE_GENERATED") == TaskStage.OUTLINE_GENERATED
