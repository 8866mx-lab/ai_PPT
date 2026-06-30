"""LangGraph task state (M2 migration)."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

AgentRole = Literal["coordinator", "planner", "executor", "verifier"]


class TaskGraphState(TypedDict, total=False):
    task_id: str
    user_message: str
    current_role: AgentRole
    need_clarification: bool
    awaiting_user: bool
    coordinator_done: bool
    planner_done: bool
    plan_id: str | None
    executor_research_done: bool
    executor_outline_done: bool
    executor_theme_done: bool
    executor_slides_done: bool
    verify_research_passed: bool
    verify_outline_passed: bool
    verify_slides_passed: bool
    active_step_index: int
    outline_page_count: int
    theme_sample_index: int | None
    total_slides: int
    error: str | None
    metadata: dict[str, Any]
