"""Tests for LangGraph integration (always enabled in Phase 3)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from src.workflow.graph.integration import langgraph_enabled, run_coordinator_planner_if_enabled


def test_langgraph_always_enabled(monkeypatch):
    monkeypatch.setattr(
        "src.workflow.graph.integration.get_app_settings",
        lambda: type("S", (), {"use_langgraph": False})(),
    )
    assert langgraph_enabled() is True


def test_langgraph_enabled_when_config_true(monkeypatch):
    monkeypatch.setattr(
        "src.workflow.graph.integration.get_app_settings",
        lambda: type("S", (), {"use_langgraph": True})(),
    )
    assert langgraph_enabled() is True


@pytest.mark.asyncio
async def test_run_coordinator_planner_invokes_graph(monkeypatch):
    monkeypatch.setattr(
        "src.workflow.graph.integration.get_app_settings",
        lambda: type("S", (), {"use_langgraph": True})(),
    )
    mock_run = AsyncMock(return_value={"planner_done": True, "awaiting_user": False})
    monkeypatch.setattr(
        "src.workflow.graph.integration._invoke_coordinator_planner_graph",
        mock_run,
    )
    ran = await run_coordinator_planner_if_enabled("task-2", user_message="ppt")
    assert ran is True
    mock_run.assert_awaited_once_with("task-2", user_message="ppt")


@pytest.mark.asyncio
async def test_run_coordinator_planner_returns_false_when_awaiting_user(monkeypatch):
    monkeypatch.setattr(
        "src.workflow.graph.integration.get_app_settings",
        lambda: type("S", (), {"use_langgraph": True})(),
    )
    monkeypatch.setattr(
        "src.workflow.graph.integration._invoke_coordinator_planner_graph",
        AsyncMock(return_value={"coordinator_done": True, "awaiting_user": True}),
    )
    ran = await run_coordinator_planner_if_enabled("task-3")
    assert ran is False
