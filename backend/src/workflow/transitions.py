"""Legal task stage transitions and guard rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.workflow.stages import (
    ACTIVE_CONTROL_STAGES,
    CONTROL_STAGES,
    TERMINAL_STAGES,
    TaskStage,
)

# Explicit adjacency: from_stage -> allowed to_stages
_TRANSITIONS: dict[TaskStage, frozenset[TaskStage]] = {
    TaskStage.INIT: frozenset({TaskStage.INTENT_PARSED, TaskStage.CANCELLED}),
    TaskStage.INTENT_PARSED: frozenset(
        {TaskStage.CLARIFYING, TaskStage.REQUIREMENT_CONFIRMED, TaskStage.CANCELLED}
    ),
    TaskStage.CLARIFYING: frozenset(
        {TaskStage.REQUIREMENT_CONFIRMED, TaskStage.CLARIFYING, TaskStage.CANCELLED}
    ),
    TaskStage.REQUIREMENT_CONFIRMED: frozenset(
        {
            TaskStage.RESEARCH_PLANNED,
            TaskStage.EVIDENCE_READY,  # research skip path
            TaskStage.CANCELLED,
        }
    ),
    TaskStage.RESEARCH_PLANNED: frozenset(
        {TaskStage.RESEARCHING, TaskStage.EVIDENCE_READY, TaskStage.CANCELLED}
    ),
    TaskStage.RESEARCHING: frozenset({TaskStage.EVIDENCE_READY, TaskStage.CANCELLED}),
    TaskStage.EVIDENCE_READY: frozenset({TaskStage.OUTLINE_GENERATED, TaskStage.CANCELLED}),
    TaskStage.OUTLINE_GENERATED: frozenset(
        {TaskStage.OUTLINE_CONFIRMED, TaskStage.OUTLINE_GENERATED, TaskStage.CANCELLED}
    ),
    TaskStage.OUTLINE_CONFIRMED: frozenset(
        {TaskStage.THEME_DRAFTED, TaskStage.CANCELLED}
    ),
    TaskStage.THEME_DRAFTED: frozenset(
        {TaskStage.STYLE_CONFIRMED, TaskStage.THEME_DRAFTED, TaskStage.CANCELLED}
    ),
    TaskStage.STYLE_CONFIRMED: frozenset(
        {TaskStage.SLIDE_PLANNING, TaskStage.CANCELLED}
    ),
    TaskStage.SLIDE_PLANNING: frozenset(
        {
            TaskStage.CONTENT_GENERATING,
            TaskStage.ASSET_GENERATING,
            TaskStage.HTML_RENDERING,
            TaskStage.VERIFYING,
            TaskStage.PREVIEW_READY,
            TaskStage.CANCELLED,
        }
    ),
    TaskStage.CONTENT_GENERATING: frozenset(
        {
            TaskStage.ASSET_GENERATING,
            TaskStage.HTML_RENDERING,
            TaskStage.SLIDE_PLANNING,
            TaskStage.CANCELLED,
        }
    ),
    TaskStage.ASSET_GENERATING: frozenset(
        {TaskStage.HTML_RENDERING, TaskStage.CONTENT_GENERATING, TaskStage.CANCELLED}
    ),
    TaskStage.HTML_RENDERING: frozenset(
        {TaskStage.VERIFYING, TaskStage.ASSET_GENERATING, TaskStage.CANCELLED}
    ),
    TaskStage.VERIFYING: frozenset(
        {
            TaskStage.HTML_RENDERING,
            TaskStage.PREVIEW_READY,
            TaskStage.SLIDE_PLANNING,
            TaskStage.CANCELLED,
        }
    ),
    TaskStage.PREVIEW_READY: frozenset(
        {TaskStage.DONE, TaskStage.EDITING, TaskStage.EXPORTING, TaskStage.CANCELLED}
    ),
    TaskStage.EDITING: frozenset(
        {
            TaskStage.CONTENT_GENERATING,
            TaskStage.ASSET_GENERATING,
            TaskStage.HTML_RENDERING,
            TaskStage.VERIFYING,
            TaskStage.PREVIEW_READY,
            TaskStage.CANCELLED,
        }
    ),
    TaskStage.EXPORTING: frozenset({TaskStage.DONE, TaskStage.PREVIEW_READY, TaskStage.CANCELLED}),
    TaskStage.DONE: frozenset({TaskStage.EXPORTING, TaskStage.EDITING}),
    TaskStage.PAUSED: frozenset({TaskStage.CANCELLED}),  # resume handled separately
    TaskStage.CANCELLED: frozenset(),
    TaskStage.FAILED_RETRYABLE: frozenset({TaskStage.INIT}),  # manual retry resets
    TaskStage.FAILED_FINAL: frozenset(),
}

# Any non-terminal workflow stage may transition to control states
_FOR_CONTROL_FROM: frozenset[TaskStage] = frozenset(
    s for s in TaskStage if s not in TERMINAL_STAGES and s not in {TaskStage.FAILED_FINAL}
)


@dataclass(frozen=True)
class TransitionContext:
    """Optional metadata for guarded transitions."""

    research_skipped: bool = False
    outline_version: int = 0
    theme_version: int = 0
    outline_confirmed: bool = False
    theme_confirmed: bool = False
    cancel_requested: bool = False
    retry_count: int = 0
    is_automatic_retry: bool = False
    is_user_retry: bool = False
    stage_progress: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class TransitionError:
    code: str
    message: str
    from_stage: str
    to_stage: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "from_stage": self.from_stage,
            "to_stage": self.to_stage,
            "details": self.details,
        }


def is_transition_allowed(
    from_stage: TaskStage,
    to_stage: TaskStage,
    ctx: TransitionContext,
) -> TransitionError | None:
    """Return None if allowed, else structured error."""
    if from_stage == to_stage:
        return None  # idempotent

    if from_stage == TaskStage.CANCELLED:
        return TransitionError(
            code="TASK_CANCELLED",
            message="已取消的任务不能继续执行",
            from_stage=from_stage.value,
            to_stage=to_stage.value,
        )

    if from_stage == TaskStage.DONE and to_stage not in {TaskStage.EXPORTING}:
        return TransitionError(
            code="TASK_DONE_LOCKED",
            message="已完成任务不能被普通执行节点重新打开",
            from_stage=from_stage.value,
            to_stage=to_stage.value,
        )

    if from_stage == TaskStage.FAILED_FINAL:
        return TransitionError(
            code="TASK_FAILED_FINAL",
            message="任务已永久失败，不能继续执行",
            from_stage=from_stage.value,
            to_stage=to_stage.value,
        )

    if ctx.cancel_requested and to_stage not in CONTROL_STAGES:
        return TransitionError(
            code="CANCEL_REQUESTED",
            message="任务已请求取消，不能进入新的执行阶段",
            from_stage=from_stage.value,
            to_stage=to_stage.value,
        )

    # Automatic retry only from FAILED_RETRYABLE
    if ctx.is_automatic_retry and from_stage != TaskStage.FAILED_RETRYABLE:
        return TransitionError(
            code="RETRY_NOT_ALLOWED",
            message="只有可重试错误状态才允许自动重试",
            from_stage=from_stage.value,
            to_stage=to_stage.value,
        )

    # User retry from FAILED_RETRYABLE resumes at a prior gate/slide stage — skip forward guards
    if from_stage == TaskStage.FAILED_RETRYABLE and ctx.is_user_retry:
        if to_stage in {
            TaskStage.INIT,
            TaskStage.OUTLINE_GENERATED,
            TaskStage.OUTLINE_CONFIRMED,
            TaskStage.THEME_DRAFTED,
            TaskStage.STYLE_CONFIRMED,
            TaskStage.SLIDE_PLANNING,
        }:
            return None

    # Guard: outline must be confirmed before theme
    if to_stage in {TaskStage.THEME_DRAFTED, TaskStage.STYLE_CONFIRMED}:
        if not ctx.outline_confirmed and ctx.outline_version < 1:
            return TransitionError(
                code="OUTLINE_NOT_CONFIRMED",
                message="没有确认的大纲不能进入主题阶段",
                from_stage=from_stage.value,
                to_stage=to_stage.value,
            )

    # Guard: theme must be confirmed before batch slide generation
    if to_stage in {
        TaskStage.SLIDE_PLANNING,
        TaskStage.CONTENT_GENERATING,
        TaskStage.ASSET_GENERATING,
        TaskStage.HTML_RENDERING,
        TaskStage.VERIFYING,
    }:
        if not ctx.theme_confirmed and ctx.theme_version < 1:
            return TransitionError(
                code="THEME_NOT_CONFIRMED",
                message="没有确认的主题不能批量生成页面",
                from_stage=from_stage.value,
                to_stage=to_stage.value,
            )

    # Research skip path
    if (
        from_stage == TaskStage.REQUIREMENT_CONFIRMED
        and to_stage == TaskStage.EVIDENCE_READY
        and not ctx.research_skipped
    ):
        return TransitionError(
            code="RESEARCH_SKIP_REQUIRED",
            message="跳过调研必须设置 researchSkipped=true",
            from_stage=from_stage.value,
            to_stage=to_stage.value,
            details={"hint": "transition via RESEARCH_PLANNED/RESEARCHING or set researchSkipped"},
        )

    allowed = _TRANSITIONS.get(from_stage, frozenset())
    if to_stage in allowed:
        return None

    if to_stage in CONTROL_STAGES and from_stage in _FOR_CONTROL_FROM:
        if to_stage == TaskStage.FAILED_RETRYABLE and not ctx.is_automatic_retry:
            if from_stage not in {TaskStage.FAILED_RETRYABLE}:
                pass  # allow explicit failure transition from services
        return None

    # PAUSED resume: allow any workflow stage if coming from PAUSED (resume target passed as to_stage)
    if from_stage == TaskStage.PAUSED and to_stage not in CONTROL_STAGES:
        return None

    return TransitionError(
        code="INVALID_TRANSITION",
        message=f"不允许从 {from_stage.value} 转换到 {to_stage.value}",
        from_stage=from_stage.value,
        to_stage=to_stage.value,
    )


def allowed_targets(from_stage: TaskStage) -> frozenset[TaskStage]:
    base = _TRANSITIONS.get(from_stage, frozenset())
    control = frozenset(
        s for s in ACTIVE_CONTROL_STAGES if from_stage in _FOR_CONTROL_FROM or from_stage == s
    )
    return base | control
