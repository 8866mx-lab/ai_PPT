"""LangGraph integration hooks — graph segments are always active (Phase 3)."""

from __future__ import annotations

import logging
from typing import Any

from src.core.config import get_app_settings

logger = logging.getLogger(__name__)


def langgraph_enabled() -> bool:
    """LangGraph is always enabled; USE_LANGGRAPH=false is deprecated."""
    if not bool(get_app_settings().use_langgraph):
        logger.warning(
            "USE_LANGGRAPH=false is deprecated and ignored; LangGraph drives C→P→E→V segments"
        )
    return True


async def _invoke_coordinator_planner_graph(
    task_id: str,
    *,
    user_message: str = "",
) -> dict[str, Any]:
    from src.workflow.graph.runner import run_coordinator_planner_graph

    result = await run_coordinator_planner_graph(task_id, user_message=user_message)
    return dict(result)


async def run_coordinator_planner_if_enabled(
    task_id: str,
    *,
    user_message: str = "",
) -> bool:
    """Run Coordinator→Planner→Executor research segment.

    Returns True when the graph segment executed (even if awaiting_user).
    """
    result = await _invoke_coordinator_planner_graph(task_id, user_message=user_message)
    logger.info(
        "LangGraph segment after clarify",
        extra={
            "task_id": task_id,
            "awaiting_user": result.get("awaiting_user"),
            "planner_done": result.get("planner_done"),
            "executor_research_done": result.get("executor_research_done"),
        },
    )
    if result.get("awaiting_user"):
        return False
    return bool(result.get("executor_research_done") or result.get("planner_done") or result.get("coordinator_done"))


async def resume_coordinator_planner_if_enabled(task_id: str) -> bool:
    """Resume graph after user submits clarification answers."""
    from src.workflow.graph.runner import resume_coordinator_planner_graph

    result = await resume_coordinator_planner_graph(task_id)
    logger.info(
        "LangGraph resumed after clarify",
        extra={
            "task_id": task_id,
            "planner_done": result.get("planner_done"),
            "executor_research_done": result.get("executor_research_done"),
        },
    )
    return bool(result.get("executor_research_done"))


async def run_executor_research_if_enabled(task_id: str, *, user_message: str = "") -> bool:
    """Run Executor research segment (coordinator→planner→executor_research)."""
    result = await _invoke_coordinator_planner_graph(task_id, user_message=user_message)
    logger.info(
        "LangGraph executor research segment",
        extra={
            "task_id": task_id,
            "executor_research_done": result.get("executor_research_done"),
        },
    )
    return bool(result.get("executor_research_done"))


async def run_executor_outline_if_enabled(task_id: str, *, user_message: str = "") -> bool:
    """Run Executor outline segment."""
    from src.workflow.graph.runner import run_executor_outline_graph

    result = await run_executor_outline_graph(task_id, user_message=user_message)
    logger.info(
        "LangGraph executor outline segment",
        extra={
            "task_id": task_id,
            "executor_outline_done": result.get("executor_outline_done"),
        },
    )
    return bool(result.get("executor_outline_done"))


async def run_executor_theme_if_enabled(task_id: str, *, user_message: str = "") -> bool:
    """Run Executor theme segment."""
    from src.workflow.graph.runner import run_executor_theme_graph

    result = await run_executor_theme_graph(task_id, user_message=user_message)
    logger.info(
        "LangGraph executor theme segment",
        extra={
            "task_id": task_id,
            "executor_theme_done": result.get("executor_theme_done"),
        },
    )
    return bool(result.get("executor_theme_done"))


async def run_executor_slides_if_enabled(task_id: str, *, user_message: str = "") -> bool:
    """Run Executor slides segment."""
    from src.workflow.graph.runner import run_executor_slides_graph

    result = await run_executor_slides_graph(task_id, user_message=user_message)
    logger.info(
        "LangGraph executor slides segment",
        extra={
            "task_id": task_id,
            "executor_slides_done": result.get("executor_slides_done"),
        },
    )
    return bool(result.get("executor_slides_done"))
