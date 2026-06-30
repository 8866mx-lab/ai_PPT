"""Workflow stage groupings for guards in API and message services."""

from __future__ import annotations

from src.workflow.stages import TaskStage, parse_stage

GENERATING_STAGES: frozenset[TaskStage] = frozenset(
    {
        TaskStage.SLIDE_PLANNING,
        TaskStage.CONTENT_GENERATING,
        TaskStage.ASSET_GENERATING,
        TaskStage.HTML_RENDERING,
        TaskStage.VERIFYING,
        TaskStage.EDITING,
    }
)

AGENT_RUNNING_STAGES: frozenset[TaskStage] = frozenset(
    {
        TaskStage.INTENT_PARSED,
        TaskStage.CLARIFYING,
        TaskStage.REQUIREMENT_CONFIRMED,
        TaskStage.RESEARCH_PLANNED,
        TaskStage.RESEARCHING,
        TaskStage.EVIDENCE_READY,
        TaskStage.OUTLINE_GENERATED,
    }
)

OUTLINE_LOCKED_STAGES: frozenset[TaskStage] = frozenset(
    {
        TaskStage.OUTLINE_CONFIRMED,
        TaskStage.THEME_DRAFTED,
        TaskStage.STYLE_CONFIRMED,
        *GENERATING_STAGES,
        TaskStage.PREVIEW_READY,
        TaskStage.EXPORTING,
        TaskStage.DONE,
    }
)

THEME_LOCKED_STAGES: frozenset[TaskStage] = frozenset(
    {
        TaskStage.STYLE_CONFIRMED,
        *GENERATING_STAGES,
        TaskStage.PREVIEW_READY,
        TaskStage.EXPORTING,
        TaskStage.DONE,
    }
)


def is_generating(stage: TaskStage | str) -> bool:
    return parse_stage(stage) in GENERATING_STAGES


def is_agent_running(stage: TaskStage | str) -> bool:
    return parse_stage(stage) in AGENT_RUNNING_STAGES


def is_outline_locked(stage: TaskStage | str) -> bool:
    return parse_stage(stage) in OUTLINE_LOCKED_STAGES


def is_theme_locked(stage: TaskStage | str) -> bool:
    return parse_stage(stage) in THEME_LOCKED_STAGES
