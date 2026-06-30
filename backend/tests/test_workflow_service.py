"""Tests for workflow_service (Phase 2 LangGraph driver)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from src.workflow.stages import TaskStage
from src.workflow.workflow_service import (
    run_stage_graph_segment,
    should_stop_at_gate,
)


def test_should_stop_at_gate_outline_confirm():
    snap = type(
        "S",
        (),
        {
            "current_stage": TaskStage.OUTLINE_GENERATED.value,
            "stage_progress": {"awaiting_outline_confirm": True},
            "cancel_requested": False,
        },
    )()
    assert should_stop_at_gate(snap) is True


def test_should_stop_at_gate_theme_confirm():
    snap = type(
        "S",
        (),
        {
            "current_stage": TaskStage.THEME_DRAFTED.value,
            "stage_progress": {"awaiting_theme_confirm": True},
            "cancel_requested": False,
        },
    )()
    assert should_stop_at_gate(snap) is True


@pytest.mark.asyncio
async def test_run_stage_graph_segment_research():
    with (
        patch(
            "src.workflow.workflow_service.run_coordinator_planner_graph",
            new_callable=AsyncMock,
            return_value={"executor_research_done": True, "metadata": {}},
        ),
        patch("src.workflow.workflow_service._sync_after_research", new_callable=AsyncMock),
    ):
        ran = await run_stage_graph_segment("t1", TaskStage.REQUIREMENT_CONFIRMED, user_message="ppt")
    assert ran is True


@pytest.mark.asyncio
async def test_run_stage_graph_segment_outline():
    with patch(
        "src.workflow.workflow_service._run_outline_segment",
        new_callable=AsyncMock,
        return_value=True,
    ):
        ran = await run_stage_graph_segment("t1", TaskStage.EVIDENCE_READY, user_message="ppt")
    assert ran is True


@pytest.mark.asyncio
async def test_run_stage_graph_segment_theme():
    with patch(
        "src.workflow.workflow_service._run_theme_segment",
        new_callable=AsyncMock,
        return_value=True,
    ):
        ran = await run_stage_graph_segment("t1", TaskStage.OUTLINE_CONFIRMED)
    assert ran is True


@pytest.mark.asyncio
async def test_run_stage_graph_segment_slides():
    with patch(
        "src.workflow.workflow_service._run_slides_segment",
        new_callable=AsyncMock,
        return_value=True,
    ):
        ran = await run_stage_graph_segment("t1", TaskStage.SLIDE_PLANNING)
    assert ran is True


@pytest.mark.asyncio
async def test_schedule_advance_delegates_to_workflow_service():
    with (
        patch("src.workflow.graph.integration.langgraph_enabled", return_value=True),
        patch("src.workflow.workflow_service.schedule_workflow") as mock_schedule,
    ):
        from src.workflow.orchestrator import schedule_advance

        schedule_advance("task-xyz", user_message="hello")
    mock_schedule.assert_called_once_with("task-xyz", user_message="hello", slide_index=None, instruction="")


@pytest.mark.asyncio
async def test_advance_workflow_first_message_advances_from_init(test_engine) -> None:
    """Regression: coordinator_node now absorbs ParseBriefNode+ClarifyNode, still moves past INIT."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    import src.db.session as db_session
    import src.workflow.graph.nodes as graph_nodes_mod
    import src.workflow.orchestrator as orch
    import src.workflow.workflow_service as wf_svc
    from src.db.models import Task
    from src.workflow.schemas.artifacts import TaskBrief
    from src.workflow.workflow_service import advance_workflow

    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)
    db_session.async_session_maker = session_factory
    wf_svc.async_session_maker = session_factory
    orch.async_session_maker = session_factory

    async with session_factory() as session:
        task = Task(title="t", current_stage=TaskStage.INIT.value, status="created")
        session.add(task)
        await session.commit()
        await session.refresh(task)
        task_id = task.id

    # coordinator_node now owns brief parsing + clarify. Mock LangGraph graph to isolate the test.
    async def _mock_coordinator(state):
        from src.workflow.service import transition_task as _tt
        from src.workflow.stages import TaskStage as _TS
        from src.db.session import async_session_maker as _asm
        async with _asm() as s:
            await _tt(s, state["task_id"], _TS.INTENT_PARSED,
                      progress=0.05, stage_progress_patch={"message": "已解析需求"})
            await _tt(s, state["task_id"], _TS.REQUIREMENT_CONFIRMED,
                      bump_brief_version=True, progress=0.15,
                      stage_progress_patch={"message": "需求已确认", "clarification_skipped": True})
        return {**state, "coordinator_done": True, "need_clarification": False,
                "awaiting_user": False, "current_role": "coordinator"}

    import src.workflow.graph.runner as runner_mod
    original_graph = runner_mod._compiled_graph
    runner_mod._compiled_graph = None

    with (
        patch("src.workflow.graph.graph.coordinator_node", _mock_coordinator),
        patch("src.workflow.graph.graph.planner_node", new_callable=AsyncMock,
              return_value={"planner_done": True, "metadata": {"steps_raw": []}}),
        patch("src.workflow.graph.graph.executor_research_node", new_callable=AsyncMock,
              return_value={"executor_research_done": True}),
        patch("src.workflow.graph.graph.verifier_research_node", new_callable=AsyncMock,
              return_value={"verify_research_passed": True}),
    ):
        runner_mod._compiled_graph = None
        await advance_workflow(task_id, user_message="我想做一个PPT，是关于欧洲战争历史的")

    runner_mod._compiled_graph = original_graph

    async with session_factory() as session:
        task = await session.get(Task, task_id)
        assert task is not None
        assert task.current_stage != TaskStage.INIT.value
