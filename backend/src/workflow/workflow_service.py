"""LangGraph workflow runtime — graph.astream driver with task stage sync.

``schedule_workflow`` is the sole advance entry for C→P→E→V segments.
Early gates (parse brief, clarify) and slide regen delegate to orchestrator
``advance_once`` via the registered WorkflowNode stubs.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from pycore.core.logger import get_logger
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Task
from src.db.session import async_session_maker
from src.workflow.events import (
    EVENT_CONFIRMATION_REQUIRED,
    EVENT_STAGE_COMPLETED,
    emit_event,
)
from src.workflow.graph.runner import (
    get_coordinator_planner_graph,
    run_coordinator_planner_graph,
    run_executor_outline_graph,
    run_executor_slides_graph,
    run_executor_theme_graph,
)
from src.workflow.graph.state import TaskGraphState
from src.workflow.lease import acquire_lease, release_lease
from src.workflow.service import transition_task
from src.workflow.snapshot import build_task_snapshot
from src.workflow.stages import TaskStage, parse_stage

logger = get_logger()

_scheduled: set[str] = set()
# Strong references to in-flight workflow tasks. asyncio only keeps weak refs to
# tasks created via create_task, so an unreferenced task may be garbage-collected
# mid-execution (silent "submit → no response"). Hold a ref until it completes.
_background_tasks: set[asyncio.Task[Any]] = set()

GATE_STAGES = frozenset(
    {
        TaskStage.PAUSED,
        TaskStage.CANCELLED,
        TaskStage.DONE,
        TaskStage.FAILED_FINAL,
        TaskStage.FAILED_RETRYABLE,
    }
)

NODE_STAGE_MAP: dict[str, TaskStage] = {
    "coordinator": TaskStage.INTENT_PARSED,
    "planner": TaskStage.RESEARCH_PLANNED,
    "executor_research": TaskStage.EVIDENCE_READY,
    "verifier_research": TaskStage.EVIDENCE_READY,
    "executor_outline": TaskStage.OUTLINE_GENERATED,
    "verifier_outline": TaskStage.OUTLINE_GENERATED,
    "executor_theme": TaskStage.THEME_DRAFTED,
    "executor_slides": TaskStage.CONTENT_GENERATING,
    "verifier_slides": TaskStage.DONE,
}


def _owner_id() -> str:
    return f"wf-{uuid.uuid4().hex[:12]}"


def should_stop_at_gate(snapshot) -> bool:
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


async def _load_snapshot(session: AsyncSession, task_id: str):
    from src.workflow.service import _load_artifact_refs

    task = await session.get(Task, task_id)
    if task is None:
        return None, None
    refs = await _load_artifact_refs(session, task_id)
    return task, build_task_snapshot(task, refs)


async def handle_node_output(
    session: AsyncSession,
    task_id: str,
    node_name: str,
    node_output: dict[str, Any],
    *,
    run_id: str | None,
) -> None:
    """Sync task row from LangGraph node output (events are emitted inside nodes)."""
    stage = NODE_STAGE_MAP.get(node_name)
    if stage is None:
        return

    patch: dict[str, Any] = {}
    if node_output.get("outline_page_count"):
        patch["page_count"] = int(node_output["outline_page_count"])
    if node_name == "executor_outline" and node_output.get("executor_outline_done"):
        patch.setdefault("message", "大纲已生成，请确认后继续")
        patch["awaiting_outline_confirm"] = True
    if node_name == "executor_theme" and node_output.get("executor_theme_done"):
        patch.setdefault("message", "主题样页已生成，自动继续逐页生成")
        patch["awaiting_theme_confirm"] = False
        patch["theme_confirmed"] = True
        if node_output.get("theme_sample_index") is not None:
            patch["sample_slide_index"] = node_output["theme_sample_index"]

    progress = {
        TaskStage.EVIDENCE_READY: 0.45,
        TaskStage.OUTLINE_GENERATED: 0.55,
        TaskStage.THEME_DRAFTED: 0.65,
        TaskStage.CONTENT_GENERATING: 0.85,
        TaskStage.DONE: 1.0,
    }.get(stage)

    kwargs: dict[str, Any] = {}
    if patch:
        kwargs["stage_progress_patch"] = patch
    if progress is not None:
        kwargs["progress"] = progress

    result = await transition_task(session, task_id, stage, active_run_id=run_id, **kwargs)
    if not result.ok:
        logger.warning(
            "Graph node stage sync failed",
            task_id=task_id,
            node=node_name,
            error=result.error.message if result.error else "unknown",
        )
        return

    if node_name == "executor_outline" and node_output.get("executor_outline_done"):
        await emit_event(
            session,
            task_id,
            event_type=EVENT_CONFIRMATION_REQUIRED,
            stage=TaskStage.OUTLINE_GENERATED.value,
            label="请确认大纲",
            run_id=run_id,
            public_payload={"reason": "outline_confirm"},
            idempotency_key=f"{task_id}:{run_id or 'graph'}:confirmation.outline",
        )
    if node_name == "verifier_slides" and node_output.get("verify_slides_passed"):
        await emit_event(
            session,
            task_id,
            event_type=EVENT_STAGE_COMPLETED,
            stage=TaskStage.DONE.value,
            label="任务已完成",
            progress=1.0,
            run_id=run_id,
            public_payload={"stage": TaskStage.DONE.value},
            idempotency_key=f"{task_id}:{run_id or 'graph'}:completed",
        )


async def stream_graph_until_interrupt(
    task_id: str,
    *,
    initial: TaskGraphState | None = None,
) -> tuple[dict[str, Any], tuple[str, ...]]:
    """Run graph via astream until interrupt or END; sync task after each node."""
    graph = get_coordinator_planner_graph()
    config = {"configurable": {"thread_id": task_id}}

    merged: dict[str, Any] = dict(initial or {})
    merged.setdefault("task_id", task_id)

    async with async_session_maker() as session:
        task = await session.get(Task, task_id)
        run_id = task.active_run_id if task else None

    stream_input: TaskGraphState | None = initial
    async for chunk in graph.astream(stream_input, config=config, stream_mode="updates"):
        for node_name, node_output in chunk.items():
            if not isinstance(node_output, dict):
                continue
            merged.update(node_output)
            async with async_session_maker() as session:
                task = await session.get(Task, task_id)
                run_id = task.active_run_id if task else run_id
                await handle_node_output(session, task_id, node_name, node_output, run_id=run_id)
                await session.commit()

    snapshot = await graph.aget_state(config)
    nxt = tuple(str(n) for n in (getattr(snapshot, "next", None) or ()))
    values = dict(snapshot.values or merged)
    return values, nxt


async def _sync_after_research(task_id: str, graph_state: dict[str, Any]) -> None:
    if not graph_state.get("executor_research_done"):
        return
    async with async_session_maker() as session:
        task = await session.get(Task, task_id)
        run_id = task.active_run_id if task else None
        metadata = graph_state.get("metadata") or {}
        evidence_count = 0
        if isinstance(metadata, dict):
            evidence_count = len(metadata.get("items") or [])
        await transition_task(
            session,
            task_id,
            TaskStage.EVIDENCE_READY,
            progress=0.45,
            stage_progress_patch={
                "message": "证据材料已就绪",
                "evidence_count": evidence_count,
            },
            set_research_skipped=bool(metadata.get("search_skipped")),
            active_run_id=run_id,
        )


async def _run_research_segment(task_id: str, user_message: str) -> bool:
    graph_state = await run_coordinator_planner_graph(task_id, user_message=user_message)
    await _sync_after_research(task_id, graph_state)
    return bool(graph_state.get("executor_research_done"))


async def _run_outline_segment(task_id: str, user_message: str) -> bool:
    graph_state = await run_executor_outline_graph(task_id, user_message=user_message)
    if graph_state.get("executor_outline_done"):
        async with async_session_maker() as session:
            task = await session.get(Task, task_id)
            run_id = task.active_run_id if task else None
            page_count = int(graph_state.get("outline_page_count") or 0)
            await transition_task(
                session,
                task_id,
                TaskStage.OUTLINE_GENERATED,
                progress=0.55,
                stage_progress_patch={
                    "message": "大纲已生成，请确认后继续",
                    "awaiting_outline_confirm": True,
                    "page_count": page_count,
                },
                active_run_id=run_id,
            )
            if task and page_count > 0:
                task.page_count = page_count
                await session.commit()
            await emit_event(
                session,
                task_id,
                event_type=EVENT_CONFIRMATION_REQUIRED,
                stage=TaskStage.OUTLINE_GENERATED.value,
                label="请确认大纲",
                run_id=run_id,
                public_payload={"reason": "outline_confirm"},
                idempotency_key=f"{task_id}:{run_id or 'graph'}:confirmation.outline",
            )
    return bool(graph_state.get("executor_outline_done"))


async def _run_theme_segment(task_id: str, user_message: str) -> bool:
    graph_state = await run_executor_theme_graph(task_id, user_message=user_message)
    return bool(graph_state.get("executor_theme_done"))


async def _run_slides_segment(task_id: str) -> bool:
    graph_state = await run_executor_slides_graph(task_id)
    return bool(graph_state.get("executor_slides_done"))


async def run_stage_graph_segment(
    task_id: str,
    stage: TaskStage,
    *,
    user_message: str = "",
) -> bool:
    """Run the LangGraph segment that matches the external task stage."""
    # Early stages are now fully owned by coordinator_node inside the graph.
    if stage in {
        TaskStage.INIT,
        TaskStage.INTENT_PARSED,
        TaskStage.CLARIFYING,
        TaskStage.REQUIREMENT_CONFIRMED,
    }:
        return await _run_research_segment(task_id, user_message)
    if stage == TaskStage.EVIDENCE_READY:
        return await _run_outline_segment(task_id, user_message)
    if stage == TaskStage.OUTLINE_CONFIRMED:
        return await _run_theme_segment(task_id, user_message)
    if stage in {TaskStage.STYLE_CONFIRMED, TaskStage.SLIDE_PLANNING}:
        return await _run_slides_segment(task_id)
    return False


async def advance_workflow(
    task_id: str,
    *,
    user_message: str = "",
    slide_index: int | None = None,
    instruction: str = "",
    max_steps: int = 25,
) -> None:
    """Advance task via LangGraph (C→P→E→V). SlideRegenNode (EDITING) falls back to advance_once."""
    from src.workflow.orchestrator import advance_once

    owner = _owner_id()
    msg = user_message

    for _ in range(max_steps):
        async with async_session_maker() as session:
            task, snapshot = await _load_snapshot(session, task_id)
            if task is None or snapshot is None:
                return
            if task.paused or task.cancel_requested:
                return
            if should_stop_at_gate(snapshot):
                return

            stage = parse_stage(snapshot.current_stage)

        async with async_session_maker() as session:
            if not await acquire_lease(session, task_id, owner=owner, stage=stage.value):
                return

        try:
            ran = await run_stage_graph_segment(task_id, stage, user_message=msg)
            msg = ""
            slide_index = None
            instruction = ""

            if ran:
                async with async_session_maker() as session:
                    _, snapshot = await _load_snapshot(session, task_id)
                    if snapshot and should_stop_at_gate(snapshot):
                        return
                continue
        finally:
            async with async_session_maker() as session:
                await release_lease(session, task_id, owner=owner)

        cont = await advance_once(
            task_id,
            user_message=msg,
            slide_index=slide_index,
            instruction=instruction,
        )
        msg = ""
        slide_index = None
        instruction = ""
        if not cont:
            return


async def _record_workflow_failure(task_id: str, exc: BaseException) -> None:
    """Persist workflow errors so the UI can show FAILED_RETRYABLE instead of silent stall."""
    from src.workflow.events import EVENT_STAGE_FAILED, emit_event
    from src.workflow.service import transition_task
    from src.workflow.stages import TaskStage

    err = {"code": 500, "message": str(exc)}
    async with async_session_maker() as session:
        task = await session.get(Task, task_id)
        if task is None:
            return
        stage = task.current_stage or TaskStage.INIT.value
        result = await transition_task(
            session,
            task_id,
            TaskStage.FAILED_RETRYABLE,
            last_error=err,
            increment_retry=True,
        )
        if result.ok:
            await emit_event(
                session,
                task_id,
                event_type=EVENT_STAGE_FAILED,
                stage=stage,
                label=str(exc),
                run_id=task.active_run_id,
                public_payload={"message": str(exc)},
                idempotency_key=f"{task_id}:workflow-failed:{task.revision}",
            )
            await session.commit()


async def _workflow_wrapper(
    task_id: str,
    *,
    user_message: str = "",
    slide_index: int | None = None,
    instruction: str = "",
) -> None:
    try:
        await advance_workflow(
            task_id,
            user_message=user_message,
            slide_index=slide_index,
            instruction=instruction,
        )
    except Exception as exc:
        logger.error("Workflow service advance failed", task_id=task_id, error=str(exc))
        await _record_workflow_failure(task_id, exc)
    finally:
        _scheduled.discard(task_id)


def schedule_workflow(
    task_id: str,
    *,
    user_message: str = "",
    slide_index: int | None = None,
    instruction: str = "",
) -> None:
    """Schedule LangGraph workflow loop (debounced per task)."""
    if task_id in _scheduled:
        logger.debug("Workflow already scheduled", task_id=task_id)
        return
    _scheduled.add(task_id)
    try:
        task = asyncio.create_task(
            _workflow_wrapper(
                task_id,
                user_message=user_message,
                slide_index=slide_index,
                instruction=instruction,
            )
        )
    except RuntimeError as exc:
        # No running event loop (e.g. called from sync context) — undo debounce
        # so the next caller can retry instead of being silently blocked forever.
        _scheduled.discard(task_id)
        logger.error("Failed to schedule workflow — no running loop", task_id=task_id, error=str(exc))
        raise
    # Keep a strong reference so the loop cannot GC the task mid-run.
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
