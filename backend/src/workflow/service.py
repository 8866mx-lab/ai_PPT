"""Domain service for task stage transitions — sole entry for mutating current_stage."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Task, TaskArtifact
from src.workflow.snapshot import (
    ArtifactRef,
    TaskSnapshot,
    build_task_snapshot,
    outline_confirmed_from_task,
    theme_confirmed_from_task,
)
from src.workflow.stages import TaskStage, legacy_status_for_stage, parse_stage
from src.workflow.transitions import TransitionContext, TransitionError, is_transition_allowed


@dataclass
class TransitionResult:
    ok: bool
    snapshot: TaskSnapshot | None = None
    error: TransitionError | None = None
    idempotent: bool = False

    def to_error_dict(self) -> dict[str, Any]:
        assert self.error is not None
        return {"code": 422, "message": self.error.message, "data": self.error.to_dict()}


async def _load_artifact_refs(session: AsyncSession, task_id: str) -> list[ArtifactRef]:
    stmt = (
        select(TaskArtifact)
        .where(TaskArtifact.task_id == task_id)
        .order_by(TaskArtifact.artifact_type, TaskArtifact.version.desc())
    )
    rows = (await session.scalars(stmt)).all()
    seen: set[tuple[str, int | None]] = set()
    refs: list[ArtifactRef] = []
    for row in rows:
        key = (row.artifact_type, row.slide_index)
        if key in seen:
            continue
        seen.add(key)
        refs.append(
            ArtifactRef(
                artifact_id=row.id,
                artifact_type=row.artifact_type,
                version=row.version,
                slide_index=row.slide_index,
            )
        )
    return refs


def _context_from_task(task: Task, ctx: TransitionContext | None) -> TransitionContext:
    base = TransitionContext(
        research_skipped=bool(task.research_skipped),
        outline_version=int(task.outline_version or 0),
        theme_version=int(task.theme_version or 0),
        outline_confirmed=outline_confirmed_from_task(task),
        theme_confirmed=theme_confirmed_from_task(task),
        cancel_requested=bool(task.cancel_requested),
        retry_count=int(task.retry_count or 0),
        stage_progress=dict(task.stage_progress or {}),
    )
    if ctx is None:
        return base
    return TransitionContext(
        research_skipped=ctx.research_skipped or base.research_skipped,
        outline_version=ctx.outline_version or base.outline_version,
        theme_version=ctx.theme_version or base.theme_version,
        outline_confirmed=ctx.outline_confirmed or base.outline_confirmed,
        theme_confirmed=ctx.theme_confirmed or base.theme_confirmed,
        cancel_requested=ctx.cancel_requested or base.cancel_requested,
        retry_count=ctx.retry_count or base.retry_count,
        is_automatic_retry=ctx.is_automatic_retry,
        is_user_retry=ctx.is_user_retry,
        stage_progress=ctx.stage_progress or base.stage_progress,
    )


async def ensure_task_stage_migrated(session: AsyncSession, task: Task) -> TaskStage:
    """Normalize legacy status column into current_stage when needed."""
    raw_current = getattr(task, "current_stage", None)
    if raw_current and raw_current not in ("", "INIT", "created"):
        stage = parse_stage(raw_current)
    elif task.status and task.status not in ("created", ""):
        stage = parse_stage(task.status)
    else:
        stage = TaskStage.INIT

    if task.current_stage != stage.value or task.status != legacy_status_for_stage(stage):
        task.current_stage = stage.value
        task.status = legacy_status_for_stage(stage)
        session.add(task)
        await session.flush()

    return stage


def resolve_task_stage(task: Task) -> TaskStage:
    """Resolve effective stage from current_stage + legacy status."""
    raw_current = getattr(task, "current_stage", None)
    if raw_current and raw_current not in ("", "INIT", "created"):
        return parse_stage(raw_current)
    if task.status and task.status not in ("created", ""):
        return parse_stage(task.status)
    return TaskStage.INIT


async def transition_task(
    session: AsyncSession,
    task_id: str,
    to_stage: TaskStage | str,
    *,
    expected_revision: int | None = None,
    context: TransitionContext | None = None,
    progress: float | None = None,
    stage_progress_patch: dict[str, Any] | None = None,
    last_error: dict[str, Any] | None = None,
    active_run_id: str | None = None,
    bump_brief_version: bool = False,
    bump_outline_version: bool = False,
    bump_theme_version: bool = False,
    bump_deck_version: bool = False,
    set_research_skipped: bool | None = None,
    set_cancel_requested: bool | None = None,
    increment_retry: bool = False,
    record_artifact: tuple[str, str | None, dict[str, Any]] | None = None,
) -> TransitionResult:
    """Transition task to *to_stage* with guards and optimistic locking.

    All business code must use this instead of writing Task.status / current_stage directly.
    """
    target = to_stage if isinstance(to_stage, TaskStage) else TaskStage(to_stage)

    task = await session.get(Task, task_id)
    if task is None:
        err = TransitionError(
            code="TASK_NOT_FOUND",
            message="任务不存在",
            from_stage="",
            to_stage=target.value,
        )
        return TransitionResult(ok=False, error=err)

    from_stage = await ensure_task_stage_migrated(session, task)
    ctx = _context_from_task(task, context)

    if expected_revision is not None and int(task.revision or 1) != expected_revision:
        err = TransitionError(
            code="REVISION_CONFLICT",
            message="任务已被其他操作更新，请刷新后重试",
            from_stage=from_stage.value,
            to_stage=target.value,
            details={"expected": expected_revision, "actual": int(task.revision or 1)},
        )
        return TransitionResult(ok=False, error=err)

    guard_err = is_transition_allowed(from_stage, target, ctx)
    if guard_err is not None:
        return TransitionResult(ok=False, error=guard_err)

    idempotent = from_stage == target

    if not idempotent:
        task.current_stage = target.value
        task.status = legacy_status_for_stage(target)
        task.revision = int(task.revision or 1) + 1

    if progress is not None:
        task.progress = max(0.0, min(1.0, float(progress)))

    if stage_progress_patch:
        merged = dict(task.stage_progress or {})
        merged.update(stage_progress_patch)
        task.stage_progress = merged

    if last_error is not None:
        task.last_error = last_error
    elif target not in {TaskStage.FAILED_RETRYABLE, TaskStage.FAILED_FINAL} and not idempotent:
        task.last_error = None

    if active_run_id is not None:
        task.active_run_id = active_run_id
    elif target == TaskStage.INIT and not idempotent:
        task.active_run_id = str(uuid.uuid4())

    if set_research_skipped is not None:
        task.research_skipped = set_research_skipped

    if set_cancel_requested is not None:
        task.cancel_requested = set_cancel_requested

    if increment_retry:
        task.retry_count = int(task.retry_count or 0) + 1

    if bump_brief_version:
        task.brief_version = int(task.brief_version or 0) + 1
    if bump_outline_version:
        task.outline_version = int(task.outline_version or 0) + 1
    if bump_theme_version:
        task.theme_version = int(task.theme_version or 0) + 1
    if bump_deck_version:
        task.deck_version = int(task.deck_version or 0) + 1

    if record_artifact is not None:
        artifact_type, slide_index_str, payload_ref = record_artifact
        slide_index = int(slide_index_str) if slide_index_str is not None else None
        version_field = {
            "brief": "brief_version",
            "outline": "outline_version",
            "theme": "theme_version",
            "deck": "deck_version",
        }.get(artifact_type)
        version = int(getattr(task, version_field, 0) or 0) if version_field else 1
        session.add(
            TaskArtifact(
                task_id=task_id,
                artifact_type=artifact_type,
                version=version,
                slide_index=slide_index,
                payload_ref=payload_ref,
            )
        )

    await session.commit()
    await session.refresh(task)

    refs = await _load_artifact_refs(session, task_id)
    snapshot = build_task_snapshot(task, refs)
    return TransitionResult(ok=True, snapshot=snapshot, idempotent=idempotent)


async def transition_task_by_id(
    task_id: str,
    to_stage: TaskStage | str,
    **kwargs: Any,
) -> TransitionResult:
    """Background-task helper using its own session."""
    from src.db.session import async_session_maker

    async with async_session_maker() as session:
        return await transition_task(session, task_id, to_stage, **kwargs)


async def ensure_outline_ready_for_confirm(
    session: AsyncSession,
    task_id: str,
) -> TransitionResult | None:
    """Compat: advance INIT/legacy tasks with outline pages to OUTLINE_GENERATED."""
    task = await session.get(Task, task_id)
    if task is None:
        return None
    stage = resolve_task_stage(task)
    if stage in {TaskStage.OUTLINE_GENERATED, TaskStage.OUTLINE_CONFIRMED}:
        return TransitionResult(ok=True, snapshot=build_task_snapshot(task), idempotent=True)

    hops: list[tuple[TaskStage, dict[str, Any]]] = [
        (TaskStage.INTENT_PARSED, {}),
        (TaskStage.REQUIREMENT_CONFIRMED, {"bump_brief_version": True}),
        (
            TaskStage.EVIDENCE_READY,
            {
                "set_research_skipped": True,
                "context": TransitionContext(research_skipped=True),
            },
        ),
        (TaskStage.OUTLINE_GENERATED, {}),
    ]
    last: TransitionResult | None = None
    for hop_stage, kwargs in hops:
        last = await transition_task(session, task_id, hop_stage, **kwargs)
        if not last.ok:
            return last
    return last


def task_stage(task: Task) -> TaskStage:
    """Read current stage from task row (no I/O)."""
    return resolve_task_stage(task)
