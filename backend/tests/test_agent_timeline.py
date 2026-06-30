"""Tests for agent timeline event helpers."""

from src.workflow.agent_timeline import _map_step_status, default_plan_id, step_id_for_index


def test_map_step_status():
    assert _map_step_status("done") == "completed"
    assert _map_step_status("running") == "running"
    assert _map_step_status("pending") == "pending"


def test_plan_id_helpers():
    assert default_plan_id("abc", "research") == "plan-abc-research"
    assert step_id_for_index(3) == "step-3"
