"""Workflow orchestrator reliability tests."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from src.db.models import Task, TaskEvent, WorkflowRun
from src.workflow.events import emit_event, list_events
from src.workflow.lease import acquire_lease, release_lease
from src.workflow.orchestrator import advance_once, cancel_task, schedule_advance
from src.workflow.recovery import recover_stale_tasks
from src.workflow.stages import TaskStage
from src.workflow.service import transition_task


@pytest.mark.asyncio
async def test_duplicate_lease_prevents_concurrent_run(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="lease-test")
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

    async with session_factory() as session:
        ok1 = await acquire_lease(session, task_id, owner="worker-a", stage="INTENT_PARSED")
        ok2 = await acquire_lease(session, task_id, owner="worker-b", stage="INTENT_PARSED")
        assert ok1 is True
        assert ok2 is False

    async with session_factory() as session:
        await release_lease(session, task_id, owner="worker-a")
        ok3 = await acquire_lease(session, task_id, owner="worker-b", stage="INTENT_PARSED")
        assert ok3 is True


@pytest.mark.asyncio
async def test_sequential_lease_acquire_does_not_crash(test_engine: AsyncEngine) -> None:
    """Second acquire on held lease must return False, not raise naive/aware TypeError."""
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="double-lease")
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

    async with session_factory() as session:
        ok1 = await acquire_lease(session, task_id, owner="outer", stage="INIT")
        ok2 = await acquire_lease(session, task_id, owner="inner", stage="INIT")
        assert ok1 is True
        assert ok2 is False


@pytest.mark.asyncio
async def test_idempotent_workflow_run(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="idem-test", current_stage=TaskStage.INIT.value, revision=1)
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

        run = WorkflowRun(
            task_id=task_id,
            run_id="run-1",
            stage="OUTLINE_GENERATED",
            idempotency_key=f"{task_id}:1:OUTLINE_GENERATED",
            status="completed",
        )
        session.add(run)
        await session.commit()

    async with session_factory() as session:
        from sqlalchemy import select

        dup = await session.scalar(
            select(WorkflowRun).where(
                WorkflowRun.idempotency_key == f"{task_id}:1:OUTLINE_GENERATED"
            )
        )
        assert dup is not None
        assert dup.status == "completed"


@pytest.mark.asyncio
async def test_events_monotonic_and_dedupe(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="evt-test")
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

        r1 = await emit_event(
            session,
            task_id,
            event_type="stage.started",
            stage="INTENT_PARSED",
            label="start",
            idempotency_key=f"{task_id}:evt1",
        )
        r2 = await emit_event(
            session,
            task_id,
            event_type="stage.started",
            stage="INTENT_PARSED",
            label="start",
            idempotency_key=f"{task_id}:evt1",
        )
        assert r1 is not None and r2 is not None
        assert r1.event_id == r2.event_id
        assert r1.sequence == r2.sequence

        rows = await list_events(session, task_id, after_sequence=0)
        assert len(rows) == 1
        assert rows[0].sequence == 1


@pytest.mark.asyncio
async def test_node_timeout_marks_failed_retryable(test_engine: AsyncEngine) -> None:
    """SlideRegenNode (EDITING) timeout → advance_once marks task FAILED_RETRYABLE.

    ParseBriefNode/ClarifyNode have been merged into coordinator_node (LangGraph),
    so we now verify timeout behaviour using SlideRegenNode at EDITING stage.
    """
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="timeout-test", current_stage=TaskStage.EDITING.value, status="created")
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

    with patch(
        "src.services.slide_service.regenerate_slide_for_orchestrator",
        new_callable=AsyncMock,
        side_effect=TimeoutError("regen timeout"),
    ):
        import src.workflow.orchestrator as orch

        orch.async_session_maker = session_factory
        await advance_once(task_id, user_message="", slide_index=1, instruction="redo")

    async with session_factory() as session:
        task = await session.get(Task, task_id)
        assert task is not None
        assert task.current_stage == TaskStage.FAILED_RETRYABLE.value


@pytest.mark.asyncio
async def test_cancel_running_task(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="cancel-test", current_stage=TaskStage.RESEARCHING.value)
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

    import src.workflow.orchestrator as orch

    orch.async_session_maker = session_factory
    async with session_factory() as session:
        ok = await cancel_task(session, task_id)
        assert ok is True

    async with session_factory() as session:
        task = await session.get(Task, task_id)
        assert task is not None
        assert task.current_stage == TaskStage.CANCELLED.value
        assert task.cancel_requested is True


@pytest.mark.asyncio
async def test_recovery_reschedules_expired_lease(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    past = datetime.now(UTC) - timedelta(minutes=10)
    async with session_factory() as session:
        task = Task(
            title="recover-test",
            current_stage=TaskStage.RESEARCHING.value,
            lease_owner="dead-worker",
            lease_expires_at=past,
            running_stage="RESEARCHING",
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

        session.add(
            WorkflowRun(
                task_id=task_id,
                run_id="r1",
                stage="RESEARCHING",
                idempotency_key=f"{task_id}:recover:1",
                status="running",
            )
        )
        await session.commit()

    import src.workflow.recovery as rec

    rec.async_session_maker = session_factory
    with patch("src.workflow.recovery.schedule_advance") as mock_schedule:
        count = await recover_stale_tasks()
        assert count == 1
        mock_schedule.assert_called_once_with(task_id)

    async with session_factory() as session:
        task = await session.get(Task, task_id)
        assert task is not None
        assert task.lease_owner is None


@pytest.mark.asyncio
async def test_sse_replay_after_sequence(test_client: AsyncClient, test_engine: AsyncEngine) -> None:
    create_resp = await test_client.post("/api/tasks", json={"title": "sse-replay"})
    task_id = create_resp.json()["data"]["id"]

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        await emit_event(
            session,
            task_id,
            event_type="stage.completed",
            stage="INTENT_PARSED",
            label="done",
        )
        await emit_event(
            session,
            task_id,
            event_type="stage.completed",
            stage="CLARIFYING",
            label="done2",
        )

    events_resp = await test_client.get(f"/api/tasks/{task_id}/events?after_sequence=1")
    assert events_resp.status_code == 200
    items = events_resp.json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["sequence"] == 2

    snap_resp = await test_client.get(f"/api/tasks/{task_id}/snapshot")
    assert snap_resp.status_code == 200
    assert snap_resp.json()["data"]["snapshot"]["task_id"] == task_id


@pytest.mark.asyncio
async def test_crash_after_output_idempotent_transition(test_engine: AsyncEngine) -> None:
    """Simulate: node finished transitions but workflow run not marked — idempotent re-commit."""
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(
            title="crash-test",
            current_stage=TaskStage.OUTLINE_GENERATED.value,
            revision=3,
            stage_progress={"awaiting_outline_confirm": True},
        )
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

        result = await transition_task(
            session,
            task_id,
            TaskStage.OUTLINE_GENERATED,
            stage_progress_patch={"awaiting_outline_confirm": True},
        )
        assert result.ok is True
        assert result.idempotent is True


@pytest.mark.asyncio
async def test_schedule_dedupes_concurrent_calls(test_engine: AsyncEngine) -> None:
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with session_factory() as session:
        task = Task(title="sched-test", current_stage=TaskStage.DONE.value)
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

    import src.workflow.workflow_service as wf_svc

    wf_svc._scheduled.clear()

    with patch.object(wf_svc, "_workflow_wrapper", new_callable=AsyncMock) as mock_adv:
        schedule_advance(task_id)
        schedule_advance(task_id)
        await asyncio.sleep(0.05)
        assert mock_adv.call_count == 1
