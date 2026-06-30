"""Task snapshot and artifact reference models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from src.utils.status_mapping import format_datetime, status_to_ui_step
from src.workflow.stages import TaskStage, legacy_status_for_stage, parse_stage


class ArtifactRef(BaseModel):
    """Lightweight pointer to a versioned artifact (no embedded HTML)."""

    artifact_id: str
    artifact_type: str
    version: int
    slide_index: int | None = None


class TaskSnapshot(BaseModel):
    """Authoritative task workflow snapshot exposed to API consumers."""

    task_id: str
    status: str = Field(description="Legacy-compatible status string for existing clients")
    current_stage: str
    ui_step: int
    progress: float = 0.0
    stage_progress: dict[str, Any] = Field(default_factory=dict)
    brief_version: int = 0
    outline_version: int = 0
    theme_version: int = 0
    deck_version: int = 0
    active_run_id: str | None = None
    revision: int = 1
    retry_count: int = 0
    cancel_requested: bool = False
    research_skipped: bool = False
    last_error: dict[str, Any] | None = None
    artifacts: list[ArtifactRef] = Field(default_factory=list)
    created_at: str
    updated_at: str


def build_task_snapshot(task: Any, artifacts: list[ArtifactRef] | None = None) -> TaskSnapshot:
    """Build snapshot from ORM Task row."""
    stage = parse_stage(getattr(task, "current_stage", None) or task.status)
    legacy = legacy_status_for_stage(stage)
    stage_progress = getattr(task, "stage_progress", None) or {}
    if not isinstance(stage_progress, dict):
        stage_progress = {}

    last_error = getattr(task, "last_error", None)
    if last_error is not None and not isinstance(last_error, dict):
        last_error = None

    return TaskSnapshot(
        task_id=task.id,
        status=legacy,
        current_stage=stage.value,
        ui_step=status_to_ui_step(legacy),
        progress=float(getattr(task, "progress", 0.0) or 0.0),
        stage_progress=stage_progress,
        brief_version=int(getattr(task, "brief_version", 0) or 0),
        outline_version=int(getattr(task, "outline_version", 0) or 0),
        theme_version=int(getattr(task, "theme_version", 0) or 0),
        deck_version=int(getattr(task, "deck_version", 0) or 0),
        active_run_id=getattr(task, "active_run_id", None),
        revision=int(getattr(task, "revision", 1) or 1),
        retry_count=int(getattr(task, "retry_count", 0) or 0),
        cancel_requested=bool(getattr(task, "cancel_requested", False)),
        research_skipped=bool(getattr(task, "research_skipped", False)),
        last_error=last_error,
        artifacts=artifacts or [],
        created_at=format_datetime(task.created_at),
        updated_at=format_datetime(task.updated_at),
    )


def theme_ready_from_snapshot(snapshot) -> bool:
    """True when theme gate has been satisfied for slide batch generation."""
    sp = getattr(snapshot, "stage_progress", None) or {}
    if isinstance(sp, dict) and sp.get("theme_confirmed"):
        return True
    theme_version = int(getattr(snapshot, "theme_version", 0) or 0)
    if theme_version < 1:
        return False
    stage = parse_stage(getattr(snapshot, "current_stage", None))
    return stage in {
        TaskStage.STYLE_CONFIRMED,
        TaskStage.SLIDE_PLANNING,
        TaskStage.CONTENT_GENERATING,
        TaskStage.ASSET_GENERATING,
        TaskStage.HTML_RENDERING,
        TaskStage.VERIFYING,
        TaskStage.PREVIEW_READY,
        TaskStage.EDITING,
        TaskStage.EXPORTING,
        TaskStage.DONE,
    }


def outline_confirmed_from_task(task: Any) -> bool:
    stage = parse_stage(getattr(task, "current_stage", None) or task.status)
    outline_version = int(getattr(task, "outline_version", 0) or 0)
    stage_progress = getattr(task, "stage_progress", None) or {}
    if isinstance(stage_progress, dict) and stage_progress.get("outline_confirmed"):
        return True
    return outline_version >= 1 and stage in {
        TaskStage.OUTLINE_CONFIRMED,
        TaskStage.THEME_DRAFTED,
        TaskStage.STYLE_CONFIRMED,
        TaskStage.SLIDE_PLANNING,
        TaskStage.CONTENT_GENERATING,
        TaskStage.ASSET_GENERATING,
        TaskStage.HTML_RENDERING,
        TaskStage.VERIFYING,
        TaskStage.PREVIEW_READY,
        TaskStage.EDITING,
        TaskStage.EXPORTING,
        TaskStage.DONE,
    }


def theme_confirmed_from_task(task: Any) -> bool:
    theme_version = int(getattr(task, "theme_version", 0) or 0)
    stage_progress = getattr(task, "stage_progress", None) or {}
    if isinstance(stage_progress, dict) and stage_progress.get("theme_confirmed"):
        return True
    return theme_version >= 1 and parse_stage(
        getattr(task, "current_stage", None) or task.status
    ) in {
        TaskStage.STYLE_CONFIRMED,
        TaskStage.SLIDE_PLANNING,
        TaskStage.CONTENT_GENERATING,
        TaskStage.ASSET_GENERATING,
        TaskStage.HTML_RENDERING,
        TaskStage.VERIFYING,
        TaskStage.PREVIEW_READY,
        TaskStage.EDITING,
        TaskStage.EXPORTING,
        TaskStage.DONE,
    }
