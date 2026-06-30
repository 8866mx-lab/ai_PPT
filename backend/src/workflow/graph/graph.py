"""Build LangGraph for Coordinator → Planner → Executor → Verifier (M4)."""

from __future__ import annotations

from typing import Any, Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from src.workflow.graph.nodes import (
    coordinator_node,
    executor_outline_node,
    executor_research_node,
    executor_slides_node,
    executor_theme_node,
    planner_node,
    planner_repair_outline_node,
    planner_repair_research_node,
    verifier_outline_node,
    verifier_research_node,
    verifier_slides_node,
)
from src.workflow.graph.state import TaskGraphState

RouteAfterCoordinator = Literal["await_user", "planner"]
RouteAfterVerifierResearch = Literal["continue", "repair", "degrade"]
RouteAfterVerifierOutline = Literal["continue_theme", "repair", "degrade"]
RouteAfterVerifierSlides = Literal["done", "degrade"]


def route_after_coordinator(state: TaskGraphState) -> RouteAfterCoordinator:
    if state.get("need_clarification"):
        return "await_user"
    return "planner"


def route_after_verifier_research(state: TaskGraphState) -> RouteAfterVerifierResearch:
    if state.get("verify_research_passed", True):
        return "continue"
    metadata = state.get("metadata") or {}
    if int(metadata.get("research_repair_count", 0)) < 1:
        return "repair"
    return "degrade"


def route_after_verifier_outline(state: TaskGraphState) -> RouteAfterVerifierOutline:
    if state.get("verify_outline_passed", True):
        return "continue_theme"
    metadata = state.get("metadata") or {}
    if int(metadata.get("outline_repair_count", 0)) < 1:
        return "repair"
    return "degrade"


def route_after_verifier_slides(state: TaskGraphState) -> RouteAfterVerifierSlides:
    if state.get("verify_slides_passed", True):
        return "done"
    return "degrade"


def build_coordinator_planner_executor_graph() -> Any:
    """C→P→E→V graph with repair replan (M4+).

    Segments (each may pause at interrupt_before):
    - clarify → research
    - outline (after evidence ready)
    - theme (after outline confirmed)
    - slides (after theme confirmed)
    """
    graph = StateGraph(TaskGraphState)
    graph.add_node("coordinator", coordinator_node)
    graph.add_node("planner", planner_node)
    graph.add_node("executor_research", executor_research_node)
    graph.add_node("verifier_research", verifier_research_node)
    graph.add_node("planner_repair_research", planner_repair_research_node)
    graph.add_node("executor_outline", executor_outline_node)
    graph.add_node("verifier_outline", verifier_outline_node)
    graph.add_node("planner_repair_outline", planner_repair_outline_node)
    graph.add_node("executor_theme", executor_theme_node)
    graph.add_node("executor_slides", executor_slides_node)
    graph.add_node("verifier_slides", verifier_slides_node)

    graph.add_edge(START, "coordinator")
    graph.add_conditional_edges(
        "coordinator",
        route_after_coordinator,
        {"await_user": END, "planner": "planner"},
    )
    graph.add_edge("planner", "executor_research")
    graph.add_edge("executor_research", "verifier_research")
    graph.add_conditional_edges(
        "verifier_research",
        route_after_verifier_research,
        {
            "continue": "executor_outline",
            "repair": "planner_repair_research",
            "degrade": "executor_outline",
        },
    )
    graph.add_edge("planner_repair_research", "executor_research")
    graph.add_edge("executor_outline", "verifier_outline")
    graph.add_conditional_edges(
        "verifier_outline",
        route_after_verifier_outline,
        {
            "continue_theme": "executor_theme",
            "repair": "planner_repair_outline",
            "degrade": END,
        },
    )
    graph.add_edge("planner_repair_outline", "executor_outline")
    graph.add_edge("executor_theme", "executor_slides")
    graph.add_edge("executor_slides", "verifier_slides")
    graph.add_conditional_edges(
        "verifier_slides",
        route_after_verifier_slides,
        {"done": END, "degrade": END},
    )

    checkpointer = MemorySaver()
    return graph.compile(
        checkpointer=checkpointer,
        interrupt_before=[
            "planner",
            "executor_outline",
            "executor_theme",
            "executor_slides",
        ],
    )


build_coordinator_planner_graph = build_coordinator_planner_executor_graph
build_full_workflow_graph = build_coordinator_planner_executor_graph
