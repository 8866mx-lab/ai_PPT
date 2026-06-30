"""Tests for LangGraph interrupt / resume (MemorySaver checkpoint) — M2-002.

Four scenarios:
1. test_interrupt_sets_awaiting_user       – first run with mock coordinator returning
                                            need_clarification=True yields awaiting_user=True,
                                            planner_done falsy.
2. test_resume_after_clarify_runs_planner – after the interrupted first run, calling
                                            resume_coordinator_planner_graph executes
                                            planner_node → planner_done=True.
3. test_resume_idempotent                 – calling resume again on an already-completed
                                            thread does NOT re-run planner_node.
4. test_resume_always_invokes_graph_even_when_config_false – USE_LANGGRAPH=false in
                                            config is deprecated; resume still invokes graph.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_coordinator_clarifying():
    """Return an async function that sets need_clarification=True."""

    async def _fn(state):
        return {
            **state,
            "current_role": "coordinator",
            "need_clarification": True,
            "awaiting_user": True,
            "coordinator_done": True,
        }

    return _fn


def _mock_coordinator_confirmed():
    """Return an async function that sets need_clarification=False."""

    async def _fn(state):
        return {
            **state,
            "current_role": "coordinator",
            "need_clarification": False,
            "awaiting_user": False,
            "coordinator_done": True,
        }

    return _fn


def _mock_planner():
    """Return an AsyncMock that sets planner_done=True."""

    async def _fn(state):
        return {**state, "current_role": "planner", "planner_done": True, "metadata": {"steps_raw": []}}

    return AsyncMock(side_effect=_fn)


def _mock_executor_research():
    """Return an AsyncMock that sets executor_research_done=True."""

    async def _fn(state):
        return {**state, "current_role": "executor", "executor_research_done": True}

    return AsyncMock(side_effect=_fn)


def _mock_verifier_research():
    """Return an AsyncMock that sets verify_research_passed=True."""

    async def _fn(state):
        return {**state, "current_role": "verifier", "verify_research_passed": True}

    return AsyncMock(side_effect=_fn)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_interrupt_sets_awaiting_user(monkeypatch):
    """First run: coordinator returns need_clarification=True.

    graph routes coordinator → await_user → END.
    Result state must have awaiting_user=True and planner_done falsy.
    """
    import src.workflow.graph.runner as runner_mod

    # Reset singleton so the graph is rebuilt fresh with patched nodes.
    monkeypatch.setattr(runner_mod, "_compiled_graph", None)

    monkeypatch.setattr(
        "src.workflow.graph.graph.coordinator_node",
        _mock_coordinator_clarifying(),
    )

    from src.workflow.graph.runner import run_coordinator_planner_graph

    result = await run_coordinator_planner_graph("ckpt-task-001")

    assert result.get("awaiting_user") is True
    assert not result.get("planner_done")


@pytest.mark.asyncio
async def test_resume_after_clarify_runs_planner(monkeypatch):
    """After interrupted first run, resume executes planner_node → planner_done=True."""
    import src.workflow.graph.runner as runner_mod

    monkeypatch.setattr(runner_mod, "_compiled_graph", None)

    planner_mock = _mock_planner()
    executor_mock = _mock_executor_research()
    verifier_mock = _mock_verifier_research()
    monkeypatch.setattr(
        "src.workflow.graph.graph.coordinator_node",
        _mock_coordinator_clarifying(),
    )
    monkeypatch.setattr("src.workflow.graph.graph.planner_node", planner_mock)
    monkeypatch.setattr("src.workflow.graph.graph.executor_research_node", executor_mock)
    monkeypatch.setattr("src.workflow.graph.graph.verifier_research_node", verifier_mock)

    from src.workflow.graph.runner import (
        resume_coordinator_planner_graph,
        run_coordinator_planner_graph,
    )

    task_id = "ckpt-task-002"

    # First run: coordinator sets awaiting_user=True, graph ends at await_user→END.
    r1 = await run_coordinator_planner_graph(task_id)
    assert r1.get("awaiting_user") is True
    assert not r1.get("planner_done")

    # Resume: should trigger planner_node → executor_research_node.
    r2 = await resume_coordinator_planner_graph(task_id)
    assert r2.get("planner_done") is True
    assert r2.get("executor_research_done") is True
    assert r2.get("verify_research_passed") is True
    planner_mock.assert_awaited()
    executor_mock.assert_awaited()
    verifier_mock.assert_awaited()


@pytest.mark.asyncio
async def test_resume_idempotent(monkeypatch):
    """Calling resume twice only runs planner_node once."""
    import src.workflow.graph.runner as runner_mod

    monkeypatch.setattr(runner_mod, "_compiled_graph", None)

    planner_mock = _mock_planner()
    executor_mock = _mock_executor_research()
    verifier_mock = _mock_verifier_research()
    monkeypatch.setattr(
        "src.workflow.graph.graph.coordinator_node",
        _mock_coordinator_clarifying(),
    )
    monkeypatch.setattr("src.workflow.graph.graph.planner_node", planner_mock)
    monkeypatch.setattr("src.workflow.graph.graph.executor_research_node", executor_mock)
    monkeypatch.setattr("src.workflow.graph.graph.verifier_research_node", verifier_mock)

    from src.workflow.graph.runner import (
        resume_coordinator_planner_graph,
        run_coordinator_planner_graph,
    )

    task_id = "ckpt-task-003"

    # First run + first resume.
    await run_coordinator_planner_graph(task_id)
    r1 = await resume_coordinator_planner_graph(task_id)
    assert r1.get("planner_done") is True
    assert r1.get("executor_research_done") is True
    assert planner_mock.await_count == 1
    assert executor_mock.await_count == 1

    # Second resume on already-completed thread: planner and executor must NOT run again.
    r2 = await resume_coordinator_planner_graph(task_id)
    assert r2.get("planner_done") is True
    assert r2.get("executor_research_done") is True
    assert planner_mock.await_count == 1  # still exactly 1
    assert executor_mock.await_count == 1  # still exactly 1


@pytest.mark.asyncio
async def test_resume_always_invokes_graph_even_when_config_false(monkeypatch):
    """USE_LANGGRAPH=false in config is deprecated; resume still runs the graph."""
    monkeypatch.setattr(
        "src.workflow.graph.integration.get_app_settings",
        lambda: type("S", (), {"use_langgraph": False})(),
    )

    from src.workflow.graph.integration import resume_coordinator_planner_if_enabled

    mock_resume = AsyncMock(return_value={"executor_research_done": True})
    monkeypatch.setattr(
        "src.workflow.graph.runner.resume_coordinator_planner_graph",
        mock_resume,
    )

    result = await resume_coordinator_planner_if_enabled("ckpt-task-disabled")
    assert result is True
    mock_resume.assert_awaited_once()
