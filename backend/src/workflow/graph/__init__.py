"""LangGraph C→P migration (M2)."""

from typing import Any

from src.workflow.graph.integration import (
    langgraph_enabled,
    resume_coordinator_planner_if_enabled,
    run_coordinator_planner_if_enabled,
)

__all__ = [
    "langgraph_enabled",
    "run_coordinator_planner_if_enabled",
    "resume_coordinator_planner_if_enabled",
    "run_coordinator_planner_graph",
]


def run_coordinator_planner_graph(*args: Any, **kwargs: Any) -> Any:
    """Lazy import so optional langgraph dep does not break default orchestrator path."""
    from src.workflow.graph.runner import run_coordinator_planner_graph as _run

    return _run(*args, **kwargs)
