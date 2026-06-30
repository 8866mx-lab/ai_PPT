"""Run LangGraph segments (parallel path to orchestrator during M2/M3 migration)."""

from __future__ import annotations

import logging
from typing import Any, cast

from src.workflow.graph.graph import build_coordinator_planner_executor_graph
from src.workflow.graph.state import TaskGraphState

logger = logging.getLogger(__name__)

_compiled_graph: Any = None


def get_coordinator_planner_graph() -> Any:
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_coordinator_planner_executor_graph()
    return _compiled_graph


def _next_nodes(state_snapshot: Any) -> tuple[str, ...]:
    nxt = getattr(state_snapshot, "next", None) or ()
    return tuple(str(n) for n in nxt)


async def _ensure_graph_ready_for_theme(graph: Any, config: dict[str, Any], task_id: str) -> None:
    """Bootstrap in-memory checkpoint when outline is confirmed but graph state was lost."""
    snapshot = await graph.aget_state(config)
    values = dict(snapshot.values or {})
    nxt = _next_nodes(snapshot)

    if values.get("executor_theme_done") or "executor_theme" in nxt:
        return
    if values.get("executor_outline_done") and values.get("verify_outline_passed", True):
        return

    from sqlalchemy import func, select

    from src.db.models import OutlinePage, Task
    from src.db.session import async_session_maker
    from src.workflow.service import task_stage
    from src.workflow.stages import TaskStage

    async with async_session_maker() as session:
        task = await session.get(Task, task_id)
        if task is None:
            return
        stage = task_stage(task)
        sp = task.stage_progress or {}
        outline_confirmed = bool(sp.get("outline_confirmed"))
        if stage not in {TaskStage.OUTLINE_CONFIRMED, TaskStage.OUTLINE_GENERATED} and not outline_confirmed:
            return
        page_count = int(task.page_count or sp.get("page_count") or 0)
        if page_count <= 0:
            page_count = int(
                await session.scalar(
                    select(func.count()).select_from(OutlinePage).where(OutlinePage.task_id == task_id)
                )
                or 0
            )

    await graph.aupdate_state(
        config,
        {
            "task_id": task_id,
            "executor_outline_done": True,
            "verify_outline_passed": True,
            "outline_page_count": page_count,
        },
        as_node="verifier_outline",
    )
    logger.info(
        "LangGraph theme checkpoint bootstrapped from task row",
        extra={"task_id": task_id, "page_count": page_count},
    )


async def _invoke_until_theme_segment_done(
    graph: Any,
    config: dict[str, Any],
) -> TaskGraphState:
    """Run graph until theme executor completes or pauses before slides."""
    result: dict[str, Any] = await graph.ainvoke(None, config=config)

    for _ in range(8):
        snapshot = await graph.aget_state(config)
        values = dict(snapshot.values or {})
        if values.get("executor_theme_done"):
            return cast(TaskGraphState, values)
        nxt = _next_nodes(snapshot)
        if "executor_slides" in nxt:
            return cast(TaskGraphState, values if values else result)
        if not nxt:
            return cast(TaskGraphState, values if values else result)
        result = await graph.ainvoke(None, config=config)

    snapshot = await graph.aget_state(config)
    return cast(TaskGraphState, dict(snapshot.values or result))


async def _invoke_until_research_segment_done(
    graph: Any,
    config: dict[str, Any],
    initial: TaskGraphState | None,
) -> TaskGraphState:
    """Run graph until research executor completes or pauses before outline."""
    result: dict[str, Any]
    if initial is not None:
        result = await graph.ainvoke(initial, config=config)
    else:
        result = await graph.ainvoke(None, config=config)

    for _ in range(12):
        snapshot = await graph.aget_state(config)
        values = dict(snapshot.values or {})
        if values.get("awaiting_user"):
            return cast(TaskGraphState, values)
        nxt = _next_nodes(snapshot)
        if "executor_outline" in nxt:
            return cast(TaskGraphState, values if values else result)
        if not nxt:
            return cast(TaskGraphState, values if values else result)
        if values.get("executor_research_done") and values.get("verify_research_passed"):
            return cast(TaskGraphState, values)
        result = await graph.ainvoke(None, config=config)

    snapshot = await graph.aget_state(config)
    return cast(TaskGraphState, dict(snapshot.values or result))


async def run_coordinator_planner_graph(
    task_id: str,
    *,
    user_message: str = "",
) -> TaskGraphState:
    """Execute Coordinator→Planner→Executor research segment.

    Stops before executor_outline (interrupt_before) for outline confirmation gate.
    """
    config = {"configurable": {"thread_id": task_id}}
    graph = get_coordinator_planner_graph()

    current = await graph.aget_state(config)
    if current and current.values.get("executor_research_done") and current.values.get(
        "verify_research_passed", True
    ):
        logger.info(
            "LangGraph executor research already done, skip run",
            extra={"task_id": task_id},
        )
        return cast(TaskGraphState, dict(current.values))

    initial: TaskGraphState = {"task_id": task_id, "user_message": user_message}
    result = await _invoke_until_research_segment_done(graph, config, initial)
    logger.info(
        "LangGraph coordinator→planner→executor research finished",
        extra={
            "task_id": task_id,
            "awaiting_user": result.get("awaiting_user"),
            "planner_done": result.get("planner_done"),
            "executor_research_done": result.get("executor_research_done"),
        },
    )
    return result


async def resume_coordinator_planner_graph(task_id: str) -> TaskGraphState:
    """Resume after clarification through planner + executor research (not outline)."""
    config = {"configurable": {"thread_id": task_id}}
    graph = get_coordinator_planner_graph()

    current = await graph.aget_state(config)
    if current and current.values.get("executor_research_done") and current.values.get(
        "verify_research_passed", True
    ):
        logger.info(
            "LangGraph research segment already completed for task_id=%s, skip resume",
            task_id,
        )
        return cast(TaskGraphState, dict(current.values))

    await graph.aupdate_state(
        config,
        {"need_clarification": False, "awaiting_user": False, "task_id": task_id},
        as_node="coordinator",
    )
    result = await _invoke_until_research_segment_done(graph, config, None)
    logger.info(
        "LangGraph resumed after clarify",
        extra={
            "task_id": task_id,
            "planner_done": result.get("planner_done"),
            "executor_research_done": result.get("executor_research_done"),
        },
    )
    return result


async def run_executor_outline_graph(task_id: str, *, user_message: str = "") -> TaskGraphState:
    """Continue graph from executor_outline interrupt through outline completion."""
    config = {"configurable": {"thread_id": task_id}}
    graph = get_coordinator_planner_graph()

    current = await graph.aget_state(config)
    if current and current.values.get("executor_outline_done"):
        logger.info(
            "LangGraph executor outline already done, skip run",
            extra={"task_id": task_id},
        )
        return cast(TaskGraphState, dict(current.values))

    result: dict[str, Any] = await graph.ainvoke(None, config=config)
    snapshot = await graph.aget_state(config)
    final = dict(snapshot.values or result)
    logger.info(
        "LangGraph executor outline finished",
        extra={
            "task_id": task_id,
            "executor_outline_done": final.get("executor_outline_done"),
        },
    )
    return cast(TaskGraphState, final)


async def run_executor_theme_graph(task_id: str, *, user_message: str = "") -> TaskGraphState:
    """Continue graph from executor_theme interrupt through theme generation."""
    from src.workflow.graph.nodes import executor_theme_node

    config = {"configurable": {"thread_id": task_id}}
    graph = get_coordinator_planner_graph()

    current = await graph.aget_state(config)
    if current and current.values.get("executor_theme_done"):
        logger.info(
            "LangGraph executor theme already done, skip run",
            extra={"task_id": task_id},
        )
        return cast(TaskGraphState, dict(current.values))

    await _ensure_graph_ready_for_theme(graph, config, task_id)
    result = await _invoke_until_theme_segment_done(graph, config)

    if not result.get("executor_theme_done"):
        logger.warning(
            "LangGraph theme segment incomplete — falling back to direct executor_theme_node",
            extra={"task_id": task_id, "next": _next_nodes(await graph.aget_state(config))},
        )
        seed: TaskGraphState = {"task_id": task_id, "user_message": user_message, **result}
        result = await executor_theme_node(seed)
        
        # Ensure slide batch continues after fallback
        if result.get("executor_theme_done"):
            from src.workflow.orchestrator import schedule_advance
            schedule_advance(task_id)
            logger.info("Scheduled slide batch after fallback theme completion", extra={"task_id": task_id})

    logger.info(
        "LangGraph executor theme finished",
        extra={
            "task_id": task_id,
            "executor_theme_done": result.get("executor_theme_done"),
        },
    )
    return cast(TaskGraphState, result)


async def run_executor_slides_graph(task_id: str, *, user_message: str = "") -> TaskGraphState:
    """Continue graph from executor_slides interrupt through slide batch generation."""
    from src.workflow.graph.nodes import executor_slides_node

    config = {"configurable": {"thread_id": task_id}}
    graph = get_coordinator_planner_graph()

    current = await graph.aget_state(config)
    if current and current.values.get("executor_slides_done"):
        logger.info(
            "LangGraph executor slides already done, skip run",
            extra={"task_id": task_id},
        )
        return cast(TaskGraphState, dict(current.values))

    seed: TaskGraphState = {"task_id": task_id, "user_message": user_message}
    if current and current.values:
        seed = {**dict(current.values), **seed}

    try:
        result: dict[str, Any] = await graph.ainvoke(None, config=config)
        snapshot = await graph.aget_state(config)
        final = dict(snapshot.values or result)
        if final.get("executor_slides_done"):
            logger.info(
                "LangGraph executor slides finished",
                extra={
                    "task_id": task_id,
                    "executor_slides_done": final.get("executor_slides_done"),
                    "total_slides": final.get("total_slides"),
                },
            )
            return cast(TaskGraphState, final)
    except Exception as exc:
        logger.warning(
            "LangGraph slides invoke failed — falling back to direct executor_slides_node",
            extra={"task_id": task_id, "error": str(exc)},
        )

    result = await executor_slides_node(seed)
    logger.info(
        "Direct executor_slides_node finished",
        extra={
            "task_id": task_id,
            "executor_slides_done": result.get("executor_slides_done"),
            "total_slides": result.get("total_slides"),
        },
    )
    return result
