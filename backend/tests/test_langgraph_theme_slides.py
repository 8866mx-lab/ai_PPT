"""Tests for LangGraph theme + slides segments (Phase 1)."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest

from src.workflow.graph.graph import route_after_verifier_outline, route_after_verifier_slides
from src.workflow.graph.integration import (
    run_executor_slides_if_enabled,
    run_executor_theme_if_enabled,
)
from src.workflow.graph.nodes import executor_slides_node, executor_theme_node
from src.workflow.graph.runner import run_executor_slides_graph, run_executor_theme_graph
from src.workflow.graph.state import TaskGraphState
from src.workflow.schemas.artifacts import DeckOutline, DeckSlide, DeckTheme, TaskBrief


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


def _sample_theme() -> DeckTheme:
    return DeckTheme(
        colorTokens={"primary": "#7c3aed"},
        typographyTokens={},
        spacingTokens={},
        radiusShadow={},
        chartPalette=[],
        imageDirection="",
        layoutRules=[],
        componentVariants={},
        version=0,
    )


def test_route_after_verifier_outline_continue_theme_when_passed():
    assert route_after_verifier_outline({"verify_outline_passed": True}) == "continue_theme"


def test_route_after_verifier_slides_done_when_passed():
    assert route_after_verifier_slides({"verify_slides_passed": True}) == "done"


@pytest.mark.asyncio
async def test_executor_theme_node_marks_done():
    task_id = str(uuid.uuid4())
    state: TaskGraphState = {"task_id": task_id, "user_message": "make ppt"}
    session = AsyncMock()
    task_row = AsyncMock(outline_version=1, stage_progress={})

    async def _get(_model, _id):
        return task_row

    session.get = AsyncMock(side_effect=_get)

    class _SessionCtx:
        async def __aenter__(self):
            return session

        async def __aexit__(self, *args):
            return None

    with (
        patch("src.services.pipeline.theme.generate_deck_theme", return_value=_sample_theme()),
        patch(
            "src.services.pipeline.theme.generate_sample_slide",
            return_value={"index": 1, "slide_id": "s1"},
        ),
        patch("src.workflow.service.transition_task", new_callable=AsyncMock, return_value=AsyncMock(ok=True)),
        patch(
            "src.workflow.artifact_store.load_artifact",
            new_callable=AsyncMock,
            side_effect=lambda _s, _t, name, **kw: (
                TaskBrief(topic="test")
                if name == "brief"
                else _sample_outline()
            ),
        ),
        patch("src.workflow.artifact_store.load_pinned", new_callable=AsyncMock, return_value=TaskBrief(topic="test")),
        patch("src.db.session.async_session_maker", return_value=_SessionCtx()),
    ):
        result = await executor_theme_node(state)

    assert result.get("executor_theme_done") is True
    assert result.get("theme_sample_index") == 1


@pytest.mark.asyncio
async def test_executor_slides_node_marks_done():
    state: TaskGraphState = {"task_id": "t-slides"}

    # executor_slides_node queries DB to check theme-confirmed guard.
    # Return None task so the guard is skipped and generation proceeds.
    class _MockSession:
        async def get(self, model, pk):
            return None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

    class _MockMaker:
        def __call__(self):
            return _MockSession()

    with (
        patch("src.db.session.async_session_maker", _MockMaker()),
        patch(
            "src.services.slide_service.generate_slides_for_orchestrator",
            return_value={"total": 3, "summary": "ok"},
        ),
    ):
        result = await executor_slides_node(state)

    assert result.get("executor_slides_done") is True
    assert result.get("total_slides") == 3


@pytest.mark.asyncio
async def test_run_executor_theme_graph_completes(monkeypatch):
    import src.workflow.graph.runner as runner_mod

    monkeypatch.setattr(runner_mod, "_compiled_graph", None)

    async def _mock_theme(state):
        return {**state, "executor_theme_done": True, "current_role": "executor"}

    monkeypatch.setattr("src.workflow.graph.graph.executor_theme_node", _mock_theme)

    task_id = "theme-task-1"
    graph = runner_mod.get_coordinator_planner_graph()
    config = {"configurable": {"thread_id": task_id}}
    await graph.aupdate_state(
        config,
        {
            "task_id": task_id,
            "executor_outline_done": True,
            "verify_outline_passed": True,
        },
        as_node="verifier_outline",
    )

    result = await run_executor_theme_graph(task_id)
    assert result.get("executor_theme_done") is True


@pytest.mark.asyncio
async def test_run_executor_slides_graph_completes(monkeypatch):
    import src.workflow.graph.runner as runner_mod

    monkeypatch.setattr(runner_mod, "_compiled_graph", None)

    async def _mock_slides(state):
        return {**state, "executor_slides_done": True, "total_slides": 2, "current_role": "executor"}

    async def _mock_verifier_slides(state):
        return {**state, "verify_slides_passed": True, "current_role": "verifier"}

    monkeypatch.setattr("src.workflow.graph.graph.executor_slides_node", _mock_slides)
    monkeypatch.setattr("src.workflow.graph.graph.verifier_slides_node", _mock_verifier_slides)

    task_id = "slides-task-1"
    graph = runner_mod.get_coordinator_planner_graph()
    config = {"configurable": {"thread_id": task_id}}
    await graph.aupdate_state(
        config,
        {
            "task_id": task_id,
            "executor_theme_done": True,
        },
        as_node="executor_theme",
    )

    result = await run_executor_slides_graph(task_id)
    assert result.get("executor_slides_done") is True
