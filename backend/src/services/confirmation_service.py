"""Idempotent confirmation handlers for Phase 3 workflow gates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import OutlinePage, Task
from src.workflow.artifact_store import load_artifact, save_artifact
from src.workflow.groups import is_outline_locked, is_theme_locked
from src.workflow.schemas.artifacts import DeckOutline, DeckTheme
from src.workflow.service import task_stage, transition_task
from src.workflow.stages import TaskStage


@dataclass
class ConfirmResult:
    ok: bool
    message: str = ""
    idempotent: bool = False
    current_stage: str = ""


async def _emit_post_clarify_narration(task_id: str) -> None:
    """Planner narration is emitted by LangGraph planner node."""
    return


async def submit_clarification(
    session: AsyncSession,
    task_id: str,
    answers: dict[str, Any],
    *,
    submit_mode: str = "manual",
) -> ConfirmResult:
    from src.services.pipeline.brief import persist_confirmed_brief
    from src.services.pipeline.clarify import apply_clarification_answers

    task = await session.get(Task, task_id)
    if task is None:
        return ConfirmResult(ok=False, message="任务不存在")

    if task_stage(task) != TaskStage.CLARIFYING:
        return ConfirmResult(ok=False, message="当前不在澄清阶段")

    brief = await apply_clarification_answers(session, task_id, answers)
    result = await transition_task(
        session,
        task_id,
        TaskStage.REQUIREMENT_CONFIRMED,
        bump_brief_version=True,
        stage_progress_patch={
            "awaiting_clarification": False,
            "message": "需求已确认",
            "clarification_submitted": True,
            "clarification_submit_mode": submit_mode,
        },
    )
    if not result.ok:
        return ConfirmResult(ok=False, message=result.error.message if result.error else "转换失败")

    ver = int((await session.get(Task, task_id)).brief_version or 1)  # type: ignore[union-attr]
    await persist_confirmed_brief(task_id, brief, ver)

    await _emit_post_clarify_narration(task_id)

    # LangGraph resume: USE_LANGGRAPH=true のみ実行、false 時は即 False 返却（no-op）
    from src.workflow.graph.integration import resume_coordinator_planner_if_enabled

    await resume_coordinator_planner_if_enabled(task_id)

    from src.workflow.orchestrator import schedule_advance

    schedule_advance(task_id)
    return ConfirmResult(ok=True, current_stage=TaskStage.REQUIREMENT_CONFIRMED.value)


async def confirm_requirements(
    session: AsyncSession,
    task_id: str,
    *,
    idempotency_key: str | None = None,
) -> ConfirmResult:
    task = await session.get(Task, task_id)
    if task is None:
        return ConfirmResult(ok=False, message="任务不存在")

    stage = task_stage(task)
    if stage == TaskStage.REQUIREMENT_CONFIRMED:
        return ConfirmResult(ok=True, idempotent=True, current_stage=stage.value)

    if stage not in {TaskStage.CLARIFYING, TaskStage.INTENT_PARSED}:
        return ConfirmResult(ok=False, message="当前阶段不能确认需求")

    result = await transition_task(
        session,
        task_id,
        TaskStage.REQUIREMENT_CONFIRMED,
        bump_brief_version=True,
        stage_progress_patch={
            "awaiting_clarification": False,
            "message": "需求已确认",
            "clarification_submitted": True,
            "clarification_skipped": True,
            "clarification_submit_mode": "skip_defaults",
        },
    )
    if not result.ok:
        return ConfirmResult(ok=False, message=result.error.message if result.error else "转换失败")

    await _emit_post_clarify_narration(task_id)

    # LangGraph resume: USE_LANGGRAPH=true のみ実行、false 時は即 False 返却（no-op）
    from src.workflow.graph.integration import resume_coordinator_planner_if_enabled

    await resume_coordinator_planner_if_enabled(task_id)

    from src.workflow.orchestrator import schedule_advance

    schedule_advance(task_id)
    return ConfirmResult(ok=True, current_stage=TaskStage.REQUIREMENT_CONFIRMED.value)


async def update_outline_deck(
    session: AsyncSession,
    task_id: str,
    outline: DeckOutline,
) -> ConfirmResult:
    from src.services.pipeline.outline import sync_outline_pages

    task = await session.get(Task, task_id)
    if task is None:
        return ConfirmResult(ok=False, message="任务不存在")

    if is_outline_locked(task_stage(task)):
        return ConfirmResult(ok=False, message="大纲已确认，不可编辑")

    outline = outline.model_copy(update={"version": 0})
    await save_artifact(session, task_id, "outline", outline, version=0, confirmed=False)
    await sync_outline_pages(session, task_id, outline)
    sp = dict(task.stage_progress or {})
    sp["outline_draft_updated_at"] = datetime.now(UTC).isoformat()
    task.stage_progress = sp
    await session.commit()
    return ConfirmResult(ok=True, message="大纲草稿已更新", current_stage=task_stage(task).value)


async def confirm_outline(
    session: AsyncSession,
    task_id: str,
    *,
    idempotency_key: str | None = None,
) -> ConfirmResult:
    task = await session.get(Task, task_id)
    if task is None:
        return ConfirmResult(ok=False, message="任务不存在")

    if is_outline_locked(task_stage(task)):
        return ConfirmResult(ok=True, idempotent=True, current_stage=task.current_stage or "")

    from src.workflow.service import ensure_outline_ready_for_confirm

    ready = await ensure_outline_ready_for_confirm(session, task_id)
    if ready is not None and not ready.ok:
        return ConfirmResult(ok=False, message=ready.error.message if ready.error else "大纲未就绪")

    count = await session.scalar(
        select(func.count()).select_from(OutlinePage).where(OutlinePage.task_id == task_id)
    )
    if not count:
        return ConfirmResult(ok=False, message="大纲为空，无法确认")

    outline = await load_artifact(session, task_id, "outline", version=0, model=DeckOutline)
    new_ver = int(task.outline_version or 0) + 1
    if outline:
        confirmed = outline.model_copy(update={"version": new_ver})
        await save_artifact(session, task_id, "outline", confirmed, version=new_ver, confirmed=True)

    confirmed_at = datetime.now(UTC).isoformat()
    result = await transition_task(
        session,
        task_id,
        TaskStage.OUTLINE_CONFIRMED,
        bump_outline_version=True,
        stage_progress_patch={
            "outline_confirmed": True,
            "awaiting_outline_confirm": False,
            "confirmed_at": confirmed_at,
            "pinned_outline_version": new_ver,
        },
        record_artifact=("outline", None, {"version": new_ver, "source": "deck_outline"}),
    )
    if not result.ok:
        return ConfirmResult(ok=False, message=result.error.message if result.error else "转换失败")

    from src.workflow.checkpoints import create_checkpoint
    from src.workflow.orchestrator import schedule_advance

    await create_checkpoint(session, task_id, stage=TaskStage.OUTLINE_CONFIRMED)
    schedule_advance(task_id)
    return ConfirmResult(ok=True, current_stage=TaskStage.OUTLINE_CONFIRMED.value)


async def update_theme_deck(
    session: AsyncSession,
    task_id: str,
    theme: DeckTheme,
) -> ConfirmResult:
    task = await session.get(Task, task_id)
    if task is None:
        return ConfirmResult(ok=False, message="任务不存在")
    if is_theme_locked(task_stage(task)):
        return ConfirmResult(ok=False, message="主题已确认，不可编辑")
    if task_stage(task) != TaskStage.THEME_DRAFTED:
        return ConfirmResult(ok=False, message="当前不在主题草稿阶段")

    await save_artifact(session, task_id, "theme", theme.model_copy(update={"version": 0}), version=0, confirmed=False)
    return ConfirmResult(ok=True, message="主题草稿已更新", current_stage=TaskStage.THEME_DRAFTED.value)


async def confirm_theme(
    session: AsyncSession,
    task_id: str,
    *,
    idempotency_key: str | None = None,
) -> ConfirmResult:
    task = await session.get(Task, task_id)
    if task is None:
        return ConfirmResult(ok=False, message="任务不存在")

    if is_theme_locked(task_stage(task)):
        return ConfirmResult(ok=True, idempotent=True, current_stage=task.current_stage or "")

    if task_stage(task) != TaskStage.THEME_DRAFTED:
        return ConfirmResult(ok=False, message="主题尚未生成或已过期")

    key = idempotency_key or f"{task_id}:confirm_theme:{task.revision}"
    new_ver = int(task.theme_version or 0) + 1
    theme = await load_artifact(session, task_id, "theme", version=0, model=DeckTheme)
    if theme:
        await save_artifact(
            session, task_id, "theme", theme.model_copy(update={"version": new_ver}), version=new_ver, confirmed=True
        )

    result = await transition_task(
        session,
        task_id,
        TaskStage.STYLE_CONFIRMED,
        bump_theme_version=True,
        stage_progress_patch={
            "theme_confirmed": True,
            "awaiting_theme_confirm": False,
            "pinned_theme_version": new_ver,
        },
        record_artifact=("theme", None, {"version": new_ver}),
    )
    if not result.ok:
        return ConfirmResult(ok=False, message=result.error.message if result.error else "转换失败")

    slide_result = await transition_task(session, task_id, TaskStage.SLIDE_PLANNING)
    if not slide_result.ok:
        return ConfirmResult(
            ok=False,
            message=slide_result.error.message if slide_result.error else "无法进入幻灯片规划",
        )

    from src.workflow.checkpoints import create_checkpoint
    from src.services import slide_service

    await create_checkpoint(session, task_id, stage=TaskStage.STYLE_CONFIRMED)
    slide_service.start_slide_generation(task_id)
    return ConfirmResult(ok=True, current_stage=TaskStage.SLIDE_PLANNING.value)
