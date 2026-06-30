"""Theme gate readiness tests (replaces SlideDeckNode.can_run)."""

from __future__ import annotations

from src.workflow.snapshot import TaskSnapshot, theme_ready_from_snapshot
from src.workflow.stages import TaskStage


def test_theme_gate_requires_confirmed_theme() -> None:
    snap = TaskSnapshot(
        task_id="t1",
        status="slide_planning",
        current_stage=TaskStage.SLIDE_PLANNING.value,
        ui_step=5,
        theme_version=0,
        outline_version=1,
        stage_progress={},
    )
    assert theme_ready_from_snapshot(snap) is False

    snap_ok = snap.model_copy(update={"theme_version": 1, "stage_progress": {"theme_confirmed": True}})
    assert theme_ready_from_snapshot(snap_ok) is True
