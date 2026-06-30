"""Task workflow stage definitions — loaded from shared/task_stages.json (single source of truth)."""

from __future__ import annotations

import json
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_STAGES_JSON = _PROJECT_ROOT / "shared" / "task_stages.json"


@lru_cache(maxsize=1)
def _load_stage_config() -> dict[str, Any]:
    with _STAGES_JSON.open(encoding="utf-8") as f:
        return json.load(f)


class TaskStage(StrEnum):
    """Unified workflow + control stages."""

    INIT = "INIT"
    INTENT_PARSED = "INTENT_PARSED"
    CLARIFYING = "CLARIFYING"
    REQUIREMENT_CONFIRMED = "REQUIREMENT_CONFIRMED"
    RESEARCH_PLANNED = "RESEARCH_PLANNED"
    RESEARCHING = "RESEARCHING"
    EVIDENCE_READY = "EVIDENCE_READY"
    OUTLINE_GENERATED = "OUTLINE_GENERATED"
    OUTLINE_CONFIRMED = "OUTLINE_CONFIRMED"
    THEME_DRAFTED = "THEME_DRAFTED"
    STYLE_CONFIRMED = "STYLE_CONFIRMED"
    SLIDE_PLANNING = "SLIDE_PLANNING"
    CONTENT_GENERATING = "CONTENT_GENERATING"
    ASSET_GENERATING = "ASSET_GENERATING"
    HTML_RENDERING = "HTML_RENDERING"
    VERIFYING = "VERIFYING"
    PREVIEW_READY = "PREVIEW_READY"
    EDITING = "EDITING"
    # RESERVED — stage exists in transitions/schema but no end-to-end export API yet.
    EXPORTING = "EXPORTING"
    DONE = "DONE"
    PAUSED = "PAUSED"
    CANCELLED = "CANCELLED"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    FAILED_FINAL = "FAILED_FINAL"


WORKFLOW_STAGES: frozenset[TaskStage] = frozenset(
    TaskStage(s) for s in _load_stage_config()["workflowStages"]
)
CONTROL_STAGES: frozenset[TaskStage] = frozenset(
    TaskStage(s) for s in _load_stage_config()["controlStages"]
)
TERMINAL_STAGES: frozenset[TaskStage] = frozenset(
    {TaskStage.DONE, TaskStage.CANCELLED, TaskStage.FAILED_FINAL}
)
ACTIVE_CONTROL_STAGES: frozenset[TaskStage] = frozenset(
    {TaskStage.PAUSED, TaskStage.CANCELLED, TaskStage.FAILED_RETRYABLE, TaskStage.FAILED_FINAL}
)

LEGACY_STATUS_TO_STAGE: dict[str, TaskStage] = {
    k: TaskStage(v) for k, v in _load_stage_config()["legacyStatusMap"].items()
}
STAGE_TO_LEGACY_STATUS: dict[TaskStage, str] = {
    TaskStage(k): v for k, v in _load_stage_config()["legacyStatusFromStage"].items()
}


def parse_stage(value: str | TaskStage | None, *, default: TaskStage = TaskStage.INIT) -> TaskStage:
    """Parse stage from string; map legacy status values when needed."""
    if value is None:
        return default
    if isinstance(value, TaskStage):
        return value
    raw = value.strip()
    if raw in LEGACY_STATUS_TO_STAGE:
        return LEGACY_STATUS_TO_STAGE[raw]
    try:
        return TaskStage(raw)
    except ValueError:
        return default


def legacy_status_for_stage(stage: TaskStage) -> str:
    """Map current stage to legacy Task.status for API backward compatibility."""
    return STAGE_TO_LEGACY_STATUS.get(stage, "created")


def is_control_stage(stage: TaskStage) -> bool:
    return stage in CONTROL_STAGES


def all_stage_values() -> list[str]:
    return [s.value for s in TaskStage]
