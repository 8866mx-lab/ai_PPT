"""Test Executor outline LangGraph node and agent.presentation convergence (M3-002)."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest

from src.workflow.graph.integration import run_executor_outline_if_enabled
from src.workflow.graph.nodes import executor_outline_node
from src.workflow.graph.runner import run_executor_outline_graph
from src.workflow.graph.state import TaskGraphState
from src.workflow.schemas.artifacts import DeckOutline, DeckSlide, TaskBrief


def _sample_outline() -> DeckOutline:
    return DeckOutline(
        deckTitle="Test",
        audience="general",
        objective="demo",
        narrative="",
        sections=[],
        slides=[
            DeckSlide(
                slideId="s1",
                index=1,
                title="封面",
                purpose="cover",
                keyPoints=[],
                evidenceIds=[],
                visualSuggestion="",
                layoutIntent="cover",
            )
        ],
        version=0,
    )


@pytest.mark.asyncio
async def test_executor_outline_node_marks_done():
    """executor_outline_node sets executor_outline_done after execute_outline_step."""
    task_id = str(uuid.uuid4())
    state: TaskGraphState = {
        "task_id": task_id,
        "user_message": "make ppt",
        "plan_id": f"plan-{task_id}-research",
    }

    with (
        patch(
            "src.services.pipeline.outline.execute_outline_step",
            return_value=_sample_outline(),
        ),
        patch("src.services.agent_service._save_assistant_message", return_value=None),
        patch(
            "src.workflow.artifact_store.load_artifact",
            side_effect=lambda _s, _t, name, **kw: (
                TaskBrief(topic="test") if name == "brief" else {"items": []}
            ),
        ),
    ):
        result = await executor_outline_node(state)

    assert result.get("executor_outline_done") is True


@pytest.mark.asyncio
async def test_execute_outline_step_emits_presentation():
    """execute_outline_step with emit_events=True calls emit_agent_presentation."""
    from src.services.pipeline.outline import execute_outline_step

    task_id = str(uuid.uuid4())
    brief = TaskBrief(topic="Test")
    plan_id = f"plan-{task_id}-research"
    session = AsyncMock()

    presentation_calls: list[dict] = []

    async def track_presentation(*args, **kwargs):
        presentation_calls.append(kwargs)

    with (
        patch("src.services.pipeline.outline.generate_deck_outline", return_value=_sample_outline()),
        patch("src.workflow.agent_timeline.emit_agent_presentation", side_effect=track_presentation),
        patch("src.workflow.agent_timeline.emit_agent_plan_step", side_effect=AsyncMock()),
        patch("src.workflow.agent_timeline.emit_agent_narration", side_effect=AsyncMock()),
        patch("src.services.agent_service._update_step_status", return_value=None),
    ):
        outline = await execute_outline_step(
            session,
            task_id,
            "user msg",
            brief,
            [],
            plan_id=plan_id,
            emit_events=True,
        )

    assert len(outline.slides) == 1
    assert len(presentation_calls) == 1
    assert presentation_calls[0]["action"] == "outline_ready"


@pytest.mark.asyncio
async def test_executor_outline_idempotent():
    """executor_outline_node skips when executor_outline_done=True."""
    state: TaskGraphState = {
        "task_id": "t1",
        "executor_outline_done": True,
    }

    with patch("src.services.pipeline.outline.execute_outline_step") as mock_step:
        result = await executor_outline_node(state)

    assert result["executor_outline_done"] is True
    mock_step.assert_not_called()


@pytest.mark.asyncio
async def test_run_executor_outline_graph_completes(monkeypatch):
    """run_executor_outline_graph returns executor_outline_done when node runs."""
    import src.workflow.graph.runner as runner_mod

    monkeypatch.setattr(runner_mod, "_compiled_graph", None)

    async def _mock_outline(state):
        return {**state, "executor_outline_done": True, "current_role": "executor"}

    async def _mock_verifier_outline(state):
        return {**state, "verify_outline_passed": True, "current_role": "verifier"}

    monkeypatch.setattr("src.workflow.graph.graph.executor_outline_node", _mock_outline)
    monkeypatch.setattr("src.workflow.graph.graph.verifier_outline_node", _mock_verifier_outline)

    task_id = "outline-task-1"
    graph = runner_mod.get_coordinator_planner_graph()
    config = {"configurable": {"thread_id": task_id}}
    await graph.aupdate_state(
        config,
        {
            "task_id": task_id,
            "executor_research_done": True,
            "verify_research_passed": True,
            "planner_done": True,
        },
        as_node="verifier_research",
    )

    result = await run_executor_outline_graph(task_id)
    assert result.get("executor_outline_done") is True
