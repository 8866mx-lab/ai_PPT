"""Workflow orchestrator — lease, idempotency, events, node execution."""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from datetime import UTC, datetime
from typing import Any

from pycore.core.logger import get_logger
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Task, WorkflowRun
from src.db.session import async_session_maker
from src.workflow.checkpoints import create_checkpoint
from src.workflow.events import (
    EVENT_CONFIRMATION_REQUIRED,
    EVENT_STAGE_COMPLETED,
    EVENT_STAGE_FAILED,
    EVENT_STAGE_STARTED,
    EVENT_TASK_CANCELLED,
    EVENT_TASK_PAUSED,
    EVENT_TASK_RESUMED,
    emit_event,
)
from src.workflow.lease import acquire_lease, release_lease
from src.workflow.nodes.base import NodeContext, NodeOutput, WorkflowNode
from src.workflow.nodes.registry import find_runnable_node
from src.workflow.service import transition_task
from src.workflow.snapshot import build_task_snapshot
from src.workflow.stages import TaskStage, parse_stage
from src.workflow.transitions import TransitionContext

logger = get_logger()

# Debounce concurrent schedule calls per task (not a second queue — orchestrator loop only)
_scheduled: set[str] = set()
_cancel_tokens: dict[str, asyncio.Event] = {}

GATE_STAGES = frozenset(
    {
        TaskStage.PAUSED,
        TaskStage.CANCELLED,
        TaskStage.DONE,
        TaskStage.FAILED_FINAL,
    }
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _owner_id() -> str:
    return str(uuid.uuid4())[:16]


async def _load_snapshot(session: AsyncSession, task_id: str):
    from src.workflow.service import _load_artifact_refs

    task = await session.get(Task, task_id)
    if task is None:
        return None, None
    refs = await _load_artifact_refs(session, task_id)
    return task, build_task_snapshot(task, refs)


def _should_stop_at_gate(snapshot) -> bool:
    stage = parse_stage(snapshot.current_stage)
    sp = snapshot.stage_progress or {}
    if stage == TaskStage.OUTLINE_GENERATED:
        return bool(sp.get("awaiting_outline_confirm"))
    if stage == TaskStage.THEME_DRAFTED:
        return bool(sp.get("awaiting_theme_confirm"))
    if stage == TaskStage.CLARIFYING:
        return bool(sp.get("awaiting_clarification"))
    if stage in GATE_STAGES:
        return True
    if getattr(snapshot, "cancel_requested", False):
        return True
    return False


async def _get_or_create_run(
    session: AsyncSession,
    task_id: str,
    run_id: str,
    stage: str,
    idempotency_key: str,
) -> tuple[WorkflowRun, bool]:
    """Return (run, already_completed)."""
    existing = await session.scalar(
        select(WorkflowRun).where(WorkflowRun.idempotency_key == idempotency_key)
    )
    if existing is not None:
        return existing, existing.status == "completed"

    row = WorkflowRun(
        task_id=task_id,
        run_id=run_id,
        stage=stage,
        idempotency_key=idempotency_key,
        status="running",
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row, False


async def _mark_run_completed(session: AsyncSession, run: WorkflowRun) -> None:
    run.status = "completed"
    run.completed_at = _utcnow()
    await session.commit()


async def _mark_run_failed(session: AsyncSession, run: WorkflowRun, error: dict[str, Any]) -> None:
    run.status = "failed"
    run.completed_at = _utcnow()
    run.error = error
    await session.commit()


async def _execute_node_with_retry(
    node: WorkflowNode,
    ctx: NodeContext,
    cancel_event: asyncio.Event,
) -> NodeOutput:
    policy = node.retry_policy
    delay = policy.base_delay_seconds
    last_exc: BaseException | None = None

    for attempt in range(1, policy.max_attempts + 1):
        if cancel_event.is_set():
            raise asyncio.CancelledError("Task cancelled")
        try:
            return await asyncio.wait_for(node.run(ctx), timeout=node.timeout_seconds)
        except asyncio.TimeoutError as exc:
            last_exc = exc
            logger.warning(
                "Node timeout",
                task_id=ctx.task_id,
                stage=node.stage.value,
                attempt=attempt,
            )
        except policy.retryable_exceptions as exc:
            last_exc = exc
            logger.warning(
                "Node retryable error",
                task_id=ctx.task_id,
                stage=node.stage.value,
                attempt=attempt,
                error=str(exc),
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            raise

        if attempt < policy.max_attempts:
            await asyncio.sleep(min(delay, policy.max_delay_seconds))
            delay = min(delay * 2, policy.max_delay_seconds)

    assert last_exc is not None
    if isinstance(last_exc, asyncio.TimeoutError):
        raise TimeoutError(f"{node.stage.value} timed out after {node.timeout_seconds}s")
    raise last_exc


async def _commit_node_output(
    session: AsyncSession,
    task_id: str,
    run_id: str,
    node: WorkflowNode,
    output: NodeOutput,
) -> None:
    node.validate_output(output)

    # Node may have advanced stage via transition_task_by_id in a separate session.
    task_row = await session.get(Task, task_id)
    if task_row is not None:
        await session.refresh(task_row)

    kwargs = dict(output.transition_kwargs)
    if output.stage_progress_patch:
        patch = dict(kwargs.get("stage_progress_patch") or {})
        patch.update(output.stage_progress_patch)
        kwargs["stage_progress_patch"] = patch
    if output.progress is not None:
        kwargs["progress"] = output.progress

    for artifact_type, slide_index, payload in output.artifact_payloads:
        result = await transition_task(
            session,
            task_id,
            output.target_stage,
            active_run_id=run_id,
            record_artifact=(artifact_type, slide_index, payload),
            **kwargs,
        )
        kwargs = {}
        if not result.ok:
            raise RuntimeError(result.error.message if result.error else "transition failed")

    if kwargs or not output.artifact_payloads:
        result = await transition_task(
            session,
            task_id,
            output.target_stage,
            active_run_id=run_id,
            **kwargs,
        )
        if not result.ok:
            raise RuntimeError(result.error.message if result.error else "transition failed")

    await create_checkpoint(
        session,
        task_id,
        stage=output.target_stage,
        artifact_refs=output.checkpoint_refs or None,
    )

    if output.target_stage == TaskStage.CLARIFYING:
        await emit_event(
            session,
            task_id,
            event_type=EVENT_CONFIRMATION_REQUIRED,
            stage=output.target_stage.value,
            label="请回答澄清问题",
            run_id=run_id,
            public_payload={"reason": "clarification"},
            idempotency_key=f"{task_id}:{run_id}:confirmation.clarify",
        )


async def advance_once(
    task_id: str,
    *,
    user_message: str = "",
    slide_index: int | None = None,
    instruction: str = "",
) -> bool:
    """Run at most one node. Returns True if caller should loop again."""
    owner = _owner_id()
    cancel_event = _cancel_tokens.setdefault(task_id, asyncio.Event())

    async with async_session_maker() as session:
        task, snapshot = await _load_snapshot(session, task_id)
        if task is None or snapshot is None:
            return False

        if task.paused:
            return False

        if _should_stop_at_gate(snapshot):
            if snapshot.stage_progress.get("awaiting_outline_confirm"):
                pass
            return False

        if task.cancel_requested:
            await _apply_cancel(session, task_id, snapshot.active_run_id)
            return False

        node = find_runnable_node(snapshot)
        if node is None:
            return False

        stage_key = node.stage.value
        revision = int(snapshot.revision or 1)
        idempotency_key = f"{task_id}:{revision}:{stage_key}"

        if not await acquire_lease(session, task_id, owner=owner, stage=stage_key):
            return False

        run_id = snapshot.active_run_id or str(uuid.uuid4())
        try:
            wf_run, already_done = await _get_or_create_run(
                session, task_id, run_id, stage_key, idempotency_key
            )
            if already_done:
                logger.debug("Idempotent skip — run already completed", task_id=task_id, key=idempotency_key)
                return False

            await emit_event(
                session,
                task_id,
                event_type=EVENT_STAGE_STARTED,
                stage=stage_key,
                label=f"开始 {stage_key}",
                run_id=run_id,
                idempotency_key=f"{idempotency_key}:started",
                public_payload={"stage": stage_key},
            )
            await session.commit()

            ctx = NodeContext(
                task_id=task_id,
                run_id=run_id,
                snapshot=snapshot,
                user_message=user_message,
                slide_index=slide_index,
                instruction=instruction,
            )

            try:
                output = await _execute_node_with_retry(node, ctx, cancel_event)
            except asyncio.CancelledError:
                await node.on_cancel(ctx)
                await _mark_run_failed(session, wf_run, {"code": "CANCELLED", "message": "已取消"})
                await transition_task(
                    session,
                    task_id,
                    TaskStage.CANCELLED,
                    set_cancel_requested=True,
                )
                await emit_event(
                    session,
                    task_id,
                    event_type=EVENT_TASK_CANCELLED,
                    stage=stage_key,
                    label="任务已取消",
                    run_id=run_id,
                    idempotency_key=f"{idempotency_key}:cancelled",
                )
                await session.commit()
                return False
            except Exception as exc:
                err = {"code": 500, "message": str(exc)}
                await _mark_run_failed(session, wf_run, err)
                await transition_task(
                    session,
                    task_id,
                    TaskStage.FAILED_RETRYABLE,
                    last_error=err,
                    increment_retry=True,
                )
                await emit_event(
                    session,
                    task_id,
                    event_type=EVENT_STAGE_FAILED,
                    stage=stage_key,
                    label=str(exc),
                    run_id=run_id,
                    public_payload={"message": str(exc)},
                    idempotency_key=f"{idempotency_key}:failed",
                )
                await session.commit()
                return False

            try:
                await _commit_node_output(session, task_id, run_id, node, output)
                await _mark_run_completed(session, wf_run)
                await emit_event(
                    session,
                    task_id,
                    event_type=EVENT_STAGE_COMPLETED,
                    stage=output.target_stage.value,
                    label=output.public_summary or output.target_stage.value,
                    progress=output.progress,
                    run_id=run_id,
                    public_payload={"stage": output.target_stage.value},
                    idempotency_key=f"{idempotency_key}:completed",
                )
                await session.commit()
                return bool(output.auto_continue)
            except Exception as exc:
                err = {"code": 500, "message": str(exc)}
                await _mark_run_failed(session, wf_run, err)
                await transition_task(
                    session,
                    task_id,
                    TaskStage.FAILED_RETRYABLE,
                    last_error=err,
                    increment_retry=True,
                )
                await emit_event(
                    session,
                    task_id,
                    event_type=EVENT_STAGE_FAILED,
                    stage=stage_key,
                    label=str(exc),
                    run_id=run_id,
                    public_payload={"message": str(exc)},
                    idempotency_key=f"{idempotency_key}:failed",
                )
                await session.commit()
                return False

        finally:
            async with async_session_maker() as release_session:
                await release_lease(release_session, task_id, owner=owner)


async def advance_task(
    task_id: str,
    *,
    user_message: str = "",
    slide_index: int | None = None,
    instruction: str = "",
    max_steps: int = 25,
) -> None:
    """Advance workflow until gate, failure, or max_steps."""
    msg = user_message
    for _ in range(max_steps):
        try:
            cont = await advance_once(
                task_id,
                user_message=msg,
                slide_index=slide_index,
                instruction=instruction,
            )
        except Exception as exc:
            logger.error("Orchestrator advance failed", task_id=task_id, error=str(exc))
            return
        msg = ""
        slide_index = None
        instruction = ""
        if not cont:
            break


async def _advance_wrapper(
    task_id: str,
    *,
    user_message: str = "",
    slide_index: int | None = None,
    instruction: str = "",
) -> None:
    try:
        await advance_task(
            task_id,
            user_message=user_message,
            slide_index=slide_index,
            instruction=instruction,
        )
    finally:
        _scheduled.discard(task_id)


def schedule_advance(
    task_id: str,
    *,
    user_message: str = "",
    slide_index: int | None = None,
    instruction: str = "",
) -> None:
    """Schedule workflow advance via LangGraph workflow_service."""
    from src.workflow.workflow_service import schedule_workflow

    schedule_workflow(
        task_id,
        user_message=user_message,
        slide_index=slide_index,
        instruction=instruction,
    )


async def _apply_cancel(
    session: AsyncSession,
    task_id: str,
    run_id: str | None,
) -> None:
    cancel_event = _cancel_tokens.get(task_id)
    if cancel_event:
        cancel_event.set()

    await transition_task(
        session,
        task_id,
        TaskStage.CANCELLED,
        set_cancel_requested=True,
    )
    await emit_event(
        session,
        task_id,
        event_type=EVENT_TASK_CANCELLED,
        stage=TaskStage.CANCELLED.value,
        label="任务已取消",
        run_id=run_id,
        idempotency_key=f"{task_id}:cancel",
    )


async def pause_task(session: AsyncSession, task_id: str) -> bool:
    task = await session.get(Task, task_id)
    if task is None:
        return False
    stage = parse_stage(task.current_stage or task.status)
    if stage in {TaskStage.CANCELLED, TaskStage.DONE, TaskStage.FAILED_FINAL}:
        return False

    sp = dict(task.stage_progress or {})
    sp["resume_stage"] = task.current_stage
    await session.execute(
        update(Task).where(Task.id == task_id).values(paused=True, stage_progress=sp)
    )
    await session.commit()

    result = await transition_task(session, task_id, TaskStage.PAUSED)
    if not result.ok:
        return False

    await emit_event(
        session,
        task_id,
        event_type=EVENT_TASK_PAUSED,
        stage=TaskStage.PAUSED.value,
        label="任务已暂停",
        run_id=task.active_run_id,
        idempotency_key=f"{task_id}:paused:{task.revision}",
    )
    return True


async def resume_task(session: AsyncSession, task_id: str) -> bool:
    task = await session.get(Task, task_id)
    if task is None or not task.paused:
        return False

    resume_stage = (task.stage_progress or {}).get("resume_stage") or TaskStage.INIT.value

    await session.execute(
        update(Task).where(Task.id == task_id).values(paused=False)
    )
    await session.commit()

    result = await transition_task(session, task_id, resume_stage)
    if not result.ok:
        return False

    await emit_event(
        session,
        task_id,
        event_type=EVENT_TASK_RESUMED,
        stage=resume_stage,
        label="任务已恢复",
        run_id=task.active_run_id,
        idempotency_key=f"{task_id}:resumed:{task.revision}",
    )
    schedule_advance(task_id)
    return True


async def cancel_task(session: AsyncSession, task_id: str) -> bool:
    task = await session.get(Task, task_id)
    if task is None:
        return False

    sp = dict(task.stage_progress or {})
    sp["resume_stage"] = task.current_stage
    await session.execute(
        update(Task)
        .where(Task.id == task_id)
        .values(cancel_requested=True, stage_progress=sp)
    )
    await session.commit()

    await _apply_cancel(session, task_id, task.active_run_id)
    return True


async def retry_failed_stage(session: AsyncSession, task_id: str) -> tuple[bool, str]:
    """Resume a FAILED_RETRYABLE task. Returns (ok, error_message)."""
    from src.workflow.retry import last_user_message, resolve_retry_target

    task = await session.get(Task, task_id)
    if task is None:
        return False, "任务不存在"

    from src.workflow.service import ensure_task_stage_migrated

    stage = await ensure_task_stage_migrated(session, task)
    if stage != TaskStage.FAILED_RETRYABLE:
        return False, f"任务不在可重试状态（当前：{stage.value}）"

    resume_stage, progress_patch = await resolve_retry_target(session, task_id, task)
    user_message = await last_user_message(session, task_id)

    result = await transition_task(
        session,
        task_id,
        resume_stage,
        context=TransitionContext(is_user_retry=True),
        last_error=None,
        stage_progress_patch=progress_patch or None,
        set_cancel_requested=False,
    )
    if not result.ok:
        msg = result.error.message if result.error else "重试准备失败"
        return False, msg

    if resume_stage == TaskStage.SLIDE_PLANNING:
        from src.services import slide_service

        slide_service.start_slide_generation(task_id)
    else:
        schedule_advance(task_id, user_message=user_message)
    return True, ""


async def get_task_snapshot(session: AsyncSession, task_id: str):
    _, snap = await _load_snapshot(session, task_id)
    return snap


# Active stages whose forward progress is driven by the LangGraph research/outline/
# theme segments via ``schedule_advance``.
_RESUME_EARLY_STAGES = frozenset(
    {
        TaskStage.INTENT_PARSED,
        TaskStage.CLARIFYING,
        TaskStage.REQUIREMENT_CONFIRMED,
        TaskStage.RESEARCH_PLANNED,
        TaskStage.RESEARCHING,
        TaskStage.EVIDENCE_READY,
        TaskStage.OUTLINE_GENERATED,
        TaskStage.OUTLINE_CONFIRMED,
    }
)
# Active stages whose forward progress is the slide batch (incl. legacy theme gate),
# resumed via ``continue_task_generation`` which is purpose-built for them.
_RESUME_SLIDE_STAGES = frozenset(
    {
        TaskStage.THEME_DRAFTED,
        TaskStage.STYLE_CONFIRMED,
        TaskStage.SLIDE_PLANNING,
        TaskStage.CONTENT_GENERATING,
        TaskStage.ASSET_GENERATING,
        TaskStage.HTML_RENDERING,
        TaskStage.VERIFYING,
    }
)


async def resume_stalled_task(task_id: str) -> bool:
    """Re-kick a task stranded in an active stage with no in-flight worker.

    A workflow can silently stall when the worker dies mid-run (server reload /
    crash) or a background task is GC'd, leaving the task at an active stage with
    no lease and no scheduled advance. This re-drives it. Safe & idempotent:
    skips paused / cancelled / terminal / failed / user-gate stages and tasks that
    still hold a live (unexpired) lease; downstream scheduling is debounced.
    """
    async with async_session_maker() as session:
        task = await session.get(Task, task_id)
        if task is None or task.paused or task.cancel_requested:
            return False

        stage = parse_stage(task.current_stage)
        sp = task.stage_progress or {}

        # User-gate stages: wait for the user, never auto-resume.
        if stage == TaskStage.CLARIFYING and sp.get("awaiting_clarification"):
            return False
        if stage == TaskStage.OUTLINE_GENERATED and sp.get("awaiting_outline_confirm"):
            return False

        # A live worker still holds an unexpired lease — leave it running.
        if task.lease_owner is not None and task.lease_expires_at is not None:
            if task.lease_expires_at > _utcnow().replace(tzinfo=None):
                return False

        is_early = stage in _RESUME_EARLY_STAGES
        is_slide = stage in _RESUME_SLIDE_STAGES

    if is_early:
        schedule_advance(task_id)
        logger.info("Resumed stalled task on open", task_id=task_id, stage=stage.value)
        return True

    if is_slide:
        async with async_session_maker() as session:
            ok, _ = await continue_task_generation(session, task_id)
        if ok:
            logger.info("Resumed stalled slide task on open", task_id=task_id, stage=stage.value)
        return ok

    return False


async def continue_task_generation(session: AsyncSession, task_id: str) -> tuple[bool, str]:
    """Resume incomplete slide batch (stalled mid-generation or after partial sample)."""
    from sqlalchemy import func, select

    from src.db.models import Slide
    from src.services import slide_service
    from src.workflow.service import ensure_task_stage_migrated, task_stage

    task = await session.get(Task, task_id)
    if task is None:
        return False, "任务不存在"

    await ensure_task_stage_migrated(session, task)
    stage = task_stage(task)

    if stage == TaskStage.FAILED_RETRYABLE:
        return await retry_failed_stage(session, task_id)

    sp = task.stage_progress or {}
    expected = int(sp.get("page_count") or task.page_count or 0)
    done = int(
        await session.scalar(select(func.count()).select_from(Slide).where(Slide.task_id == task_id)) or 0
    )

    if expected > 0 and done >= expected:
        return False, "所有页面已生成"

    if stage in {TaskStage.DONE, TaskStage.PREVIEW_READY} and done >= expected:
        return False, "生成已完成"

    # Legacy theme gate — auto-confirm then continue.
    if stage == TaskStage.THEME_DRAFTED and sp.get("awaiting_theme_confirm"):
        from src.services.confirmation_service import confirm_theme

        result = await confirm_theme(session, task_id)
        if not result.ok:
            return False, result.message or "无法确认主题"
        return True, ""

    # Do not backward-transition (e.g. HTML_RENDERING → SLIDE_PLANNING); reschedule workflow.
    slide_service.start_slide_generation(task_id)
    return True, ""
