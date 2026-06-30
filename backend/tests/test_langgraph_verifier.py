"""Tests for LangGraph Verifier + repair replan (M4)."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest

from src.workflow.graph.graph import (
    route_after_verifier_outline,
    route_after_verifier_research,
)
from src.workflow.graph.nodes import planner_repair_research_node, verifier_research_node
from src.workflow.graph.state import TaskGraphState
from src.workflow.graph.verifier import VerifyOutcome, verify_outline_artifacts, verify_research_artifacts


@pytest.mark.asyncio
async def test_verify_research_fails_without_evidence():
    session = AsyncMock()
    with patch(
        "src.workflow.graph.verifier.load_artifact",
        side_effect=lambda _s, _t, name, **kw: None if name == "evidence_bundle" else None,
    ):
        outcome = await verify_research_artifacts(session, "t1", search_skipped=False)
    assert not outcome.passed
    assert outcome.repair_target == "research"


@pytest.mark.asyncio
async def test_verify_research_passes_when_skipped():
    session = AsyncMock()
    outcome = await verify_research_artifacts(session, "t1", search_skipped=True)
    assert outcome.passed


@pytest.mark.asyncio
async def test_route_after_verifier_research_repair_once():
    state: TaskGraphState = {
        "verify_research_passed": False,
        "metadata": {"research_repair_count": 0},
    }
    assert route_after_verifier_research(state) == "repair"
    state["metadata"] = {"research_repair_count": 1}
    assert route_after_verifier_research(state) == "degrade"


@pytest.mark.asyncio
async def test_planner_repair_emits_verify_issue():
    task_id = str(uuid.uuid4())
    state: TaskGraphState = {
        "task_id": task_id,
        "metadata": {"verify_issues": ["无证据"], "research_repair_count": 0},
    }
    issue_calls: list[dict] = []
    plan_calls: list[dict] = []

    async def track_issue(*args, **kwargs):
        issue_calls.append(kwargs)

    async def track_plan(*args, **kwargs):
        plan_calls.append(kwargs)

    with (
        patch("src.workflow.agent_timeline.emit_agent_verify_issue", side_effect=track_issue),
        patch("src.workflow.agent_timeline.emit_agent_narration", side_effect=AsyncMock()),
        patch("src.workflow.agent_timeline.emit_agent_plan", side_effect=track_plan),
    ):
        result = await planner_repair_research_node(state)

    assert len(issue_calls) == 1
    assert len(plan_calls) == 1
    assert result.get("executor_research_done") is False
    assert result["metadata"]["research_repair_count"] == 1


@pytest.mark.asyncio
async def test_verifier_research_node_sets_passed():
    task_id = str(uuid.uuid4())
    state: TaskGraphState = {
        "task_id": task_id,
        "metadata": {"search_skipped": True},
    }
    with patch(
        "src.workflow.graph.verifier.verify_research_artifacts",
        return_value=VerifyOutcome(passed=True, issues=(), repair_target="research"),
    ):
        result = await verifier_research_node(state)
    assert result.get("verify_research_passed") is True


def test_route_after_verifier_outline_continue_theme():
    assert route_after_verifier_outline({"verify_outline_passed": True}) == "continue_theme"
    assert (
        route_after_verifier_outline(
            {"verify_outline_passed": False, "metadata": {"outline_repair_count": 0}}
        )
        == "repair"
    )
