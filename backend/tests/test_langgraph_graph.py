"""Tests for LangGraph coordinator→planner skeleton."""

from __future__ import annotations

import pytest

from src.workflow.graph.graph import route_after_coordinator


def test_route_after_coordinator_await_user_when_clarifying():
    assert route_after_coordinator({"need_clarification": True}) == "await_user"


def test_route_after_coordinator_planner_when_ready():
    assert route_after_coordinator({"need_clarification": False}) == "planner"
