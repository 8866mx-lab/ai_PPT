"""Test Executor LangGraph node and event convergence (M3-001)."""

from __future__ import annotations

import uuid
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from src.workflow.graph.executor import execute_research_step
from src.workflow.graph.integration import langgraph_enabled, run_executor_research_if_enabled
from src.workflow.graph.nodes import executor_research_node, planner_node
from src.workflow.graph.runner import get_coordinator_planner_graph
from src.workflow.graph.state import TaskGraphState
from src.workflow.graph.verifier import VerifyOutcome
from src.workflow.schemas.artifacts import TaskBrief


@pytest.fixture
def mock_session():
    """Mock AsyncSession for tests that don't need real DB."""
    return AsyncMock()


@pytest.fixture
def mock_search_available():
    with patch("src.workflow.graph.executor.search_adapter.is_search_available", return_value=True):
        yield


@pytest.fixture
def mock_search_unavailable():
    with patch("src.workflow.graph.executor.search_adapter.is_search_available", return_value=False):
        yield


@pytest.fixture
def mock_search_results():
    return [
        {"title": "Test Result 1", "url": "https://example.com/1", "snippet": "Snippet 1"},
        {"title": "Test Result 2", "url": "https://example.com/2", "snippet": "Snippet 2"},
    ]


@pytest.fixture
def mock_steps_raw():
    return [
        {"name": "收集资料", "description": "搜索相关主题"},
        {"name": "整理要点", "description": "归纳核心内容"},
    ]


@pytest.mark.asyncio
async def test_executor_emits_search_read_summary(
    mock_session,
    mock_search_available,
    mock_search_results,
    mock_steps_raw,
):
    """Test executor node emits search/read/summary events."""
    task_id = str(uuid.uuid4())
    brief = TaskBrief(topic="Test Topic", audience="general", slide_count_target=10)
    plan_id = f"{task_id}_research"

    emit_calls = []

    async def track_narration(*args, **kwargs):
        emit_calls.append("narration")

    async def track_search(*args, **kwargs):
        emit_calls.append("search")

    async def track_read(*args, **kwargs):
        emit_calls.append("read")

    async def track_summary(*args, **kwargs):
        emit_calls.append("summary")

    with (
        patch("src.workflow.graph.executor.emit_agent_narration", side_effect=track_narration),
        patch("src.workflow.graph.executor.emit_agent_search", side_effect=track_search),
        patch("src.workflow.graph.executor.emit_agent_read", side_effect=track_read),
        patch("src.workflow.graph.executor.emit_agent_summary", side_effect=track_summary),
        patch("src.workflow.graph.executor.emit_agent_plan_step", side_effect=AsyncMock()),
        patch("src.workflow.graph.executor.search_adapter.web_search", return_value=mock_search_results),
        patch("src.workflow.graph.executor.agent_service._stage_summarize", return_value=[]),
        patch("src.workflow.graph.executor.agent_service._save_evidence", return_value=None),
        patch("src.workflow.graph.executor.agent_service._update_step_status", return_value=None),
        patch("src.workflow.graph.executor.agent_service._emit_status", return_value=None),
        patch("src.workflow.graph.executor.save_artifact", return_value=None),
    ):
        plan, items, skipped = await execute_research_step(
            mock_session, task_id, "user message", brief, plan_id, mock_steps_raw
        )

    assert not skipped
    assert "narration" in emit_calls
    assert "search" in emit_calls
    assert "read" in emit_calls
    assert "summary" in emit_calls


@pytest.mark.asyncio
async def test_executor_skips_search_when_unavailable(
    mock_session,
    mock_search_unavailable,
    mock_steps_raw,
):
    """Test executor skips search when key unavailable."""
    task_id = str(uuid.uuid4())
    brief = TaskBrief(topic="Test Topic", audience="general", slide_count_target=10)
    plan_id = f"{task_id}_research"

    emit_calls = []

    async def track_narration(*args, **kwargs):
        emit_calls.append("narration")

    async def track_search(*args, **kwargs):
        emit_calls.append("search")

    with (
        patch("src.workflow.graph.executor.emit_agent_narration", side_effect=track_narration),
        patch("src.workflow.graph.executor.emit_agent_search", side_effect=track_search),
        patch("src.workflow.graph.executor.emit_agent_plan_step", side_effect=AsyncMock()),
        patch("src.workflow.graph.executor.agent_service._stage_summarize", return_value=[]),
        patch("src.workflow.graph.executor.agent_service._save_evidence", return_value=None),
        patch("src.workflow.graph.executor.agent_service._update_step_status", return_value=None),
        patch("src.workflow.graph.executor.agent_service._emit_status", return_value=None),
        patch("src.workflow.graph.executor.save_artifact", return_value=None),
    ):
        plan, items, skipped = await execute_research_step(
            mock_session, task_id, "user message", brief, plan_id, mock_steps_raw
        )

    assert skipped
    assert "narration" in emit_calls
    assert "search" not in emit_calls


@pytest.mark.asyncio
async def test_planner_emits_plan_not_executor(mock_steps_raw):
    """Test planner_node emits agent.plan once."""
    task_id = str(uuid.uuid4())
    state: TaskGraphState = {
        "task_id": task_id,
        "user_message": "test message",
    }

    emit_plan_calls = []

    async def track_emit_plan(*args, **kwargs):
        emit_plan_calls.append(kwargs)

    with (
        patch("src.workflow.agent_timeline.emit_agent_plan", side_effect=track_emit_plan),
        patch("src.workflow.agent_timeline.emit_agent_narration", side_effect=AsyncMock()),
        patch("src.services.agent_service._stage_planning", return_value=mock_steps_raw),
        patch("src.services.agent_service._save_plan_steps", return_value=None),
        patch("src.services.agent_service._emit_status", return_value=None),
        patch("src.workflow.artifact_store.load_artifact", return_value=TaskBrief(topic="test")),
    ):
        result = await planner_node(state)

    assert result["planner_done"] is True
    assert len(emit_plan_calls) == 1
    assert "plan_id" in emit_plan_calls[0]


@pytest.mark.asyncio
async def test_no_duplicate_events_langgraph_on(mock_steps_raw, mock_search_results):
    """Test planner+executor full graph without duplicate plan/search events."""
    task_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": task_id}}

    emit_plan_calls = []
    emit_search_calls = []

    async def track_plan(*args, **kwargs):
        emit_plan_calls.append(kwargs)

    async def track_search(*args, **kwargs):
        emit_search_calls.append(kwargs)

    with (
        patch("src.workflow.agent_timeline.emit_agent_plan", side_effect=track_plan),
        patch("src.workflow.agent_timeline.emit_agent_narration", side_effect=AsyncMock()),
        patch("src.services.agent_service._stage_planning", return_value=mock_steps_raw),
        patch("src.services.agent_service._save_plan_steps", return_value=None),
        patch("src.services.agent_service._emit_status", return_value=None),
        patch("src.workflow.artifact_store.load_artifact", return_value=TaskBrief(topic="test")),
        patch("src.workflow.graph.executor.emit_agent_search", side_effect=track_search),
        patch("src.workflow.graph.executor.emit_agent_read", side_effect=AsyncMock()),
        patch("src.workflow.graph.executor.emit_agent_summary", side_effect=AsyncMock()),
        patch("src.workflow.graph.executor.emit_agent_plan_step", side_effect=AsyncMock()),
        patch("src.workflow.graph.executor.emit_agent_narration", side_effect=AsyncMock()),
        patch("src.workflow.graph.executor.search_adapter.is_search_available", return_value=True),
        patch("src.workflow.graph.executor.search_adapter.web_search", return_value=mock_search_results),
        patch("src.workflow.graph.executor.agent_service._stage_summarize", return_value=[]),
        patch("src.workflow.graph.executor.agent_service._save_evidence", return_value=None),
        patch("src.workflow.graph.executor.agent_service._update_step_status", return_value=None),
        patch("src.workflow.graph.executor.save_artifact", return_value=None),
        patch(
            "src.workflow.graph.verifier.verify_research_artifacts",
            return_value=VerifyOutcome(passed=True, issues=(), repair_target="research"),
        ),
    ):
        graph = get_coordinator_planner_graph()
        await graph.aupdate_state(
            config,
            {"need_clarification": False, "task_id": task_id, "user_message": "test"},
            as_node="coordinator",
        )
        result = await graph.ainvoke(None, config=config)

    assert result.get("executor_research_done") is True
    assert len(emit_plan_calls) == 1
    assert len(emit_search_calls) == 1


@pytest.mark.asyncio
async def test_executor_research_idempotent(mock_steps_raw):
    """Test executor_research_node is idempotent when executor_research_done=True."""
    task_id = str(uuid.uuid4())
    state: TaskGraphState = {
        "task_id": task_id,
        "user_message": "test",
        "executor_research_done": True,
        "plan_id": "test_plan",
        "metadata": {"steps_raw": mock_steps_raw},
    }

    with patch("src.workflow.graph.executor.execute_research_step") as mock_execute:
        result = await executor_research_node(state)

    assert result["executor_research_done"] is True
    mock_execute.assert_not_called()
