"""User retry target resolution for FAILED_RETRYABLE tasks."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Message, Task
from src.workflow.checkpoints import latest_checkpoint
from src.workflow.service import ensure_task_stage_migrated
from src.workflow.snapshot import outline_confirmed_from_task, theme_confirmed_from_task
from src.workflow.stages import TaskStage

_USER_RETRY_TARGETS = frozenset(
    {
        TaskStage.INIT,
        TaskStage.OUTLINE_GENERATED,
        TaskStage.OUTLINE_CONFIRMED,
        TaskStage.THEME_DRAFTED,
        TaskStage.STYLE_CONFIRMED,
        TaskStage.SLIDE_PLANNING,
    }
)


def user_retry_targets() -> frozenset[TaskStage]:
    return _USER_RETRY_TARGETS


async def last_user_message(session: AsyncSession, task_id: str) -> str:
    stmt = (
        select(Message.content)
        .where(Message.task_id == task_id, Message.role == "user")
        .order_by(Message.created_at.desc())
        .limit(1)
    )
    content = await session.scalar(stmt)
    return str(content or "")


def _error_text(task: Task) -> str:
    err = getattr(task, "last_error", None) or {}
    if isinstance(err, dict):
        return str(err.get("message") or err.get("code") or "")
    return str(err)


async def resolve_retry_target(
    session: AsyncSession,
    task_id: str,
    task: Task,
) -> tuple[TaskStage, dict[str, Any]]:
    """Pick resume stage after user retry — avoid blind INIT reset when possible."""
    await ensure_task_stage_migrated(session, task)
    err_text = _error_text(task)

    if "主题" in err_text or "THEME_NOT_CONFIRMED" in err_text:
        if int(task.outline_version or 0) >= 1 and int(task.theme_version or 0) >= 1:
            return TaskStage.SLIDE_PLANNING, {"message": "正在规划幻灯片页面结构"}
        if int(task.outline_version or 0) >= 1:
            return TaskStage.OUTLINE_CONFIRMED, {
                "outline_confirmed": True,
                "awaiting_outline_confirm": False,
                "message": "正在重新生成主题并继续…",
            }

    if "大纲" in err_text or "OUTLINE_NOT_CONFIRMED" in err_text:
        return TaskStage.OUTLINE_GENERATED, {
            "awaiting_outline_confirm": True,
            "message": "大纲已生成，请确认后继续",
        }

    if outline_confirmed_from_task(task) and not theme_confirmed_from_task(task):
        if int(task.theme_version or 0) < 1:
            return TaskStage.OUTLINE_CONFIRMED, {
                "outline_confirmed": True,
                "awaiting_outline_confirm": False,
                "message": "正在生成主题样页…",
            }
        return TaskStage.SLIDE_PLANNING, {"message": "正在规划幻灯片页面结构"}

    if outline_confirmed_from_task(task) and theme_confirmed_from_task(task):
        return TaskStage.SLIDE_PLANNING, {"message": "正在规划幻灯片页面结构"}

    if outline_confirmed_from_task(task) and int(task.theme_version or 0) >= 1:
        return TaskStage.SLIDE_PLANNING, {"message": "正在规划幻灯片页面结构"}

    cp = await latest_checkpoint(session, task_id)
    if cp is not None:
        try:
            cp_stage = TaskStage(cp.stage)
        except ValueError:
            cp_stage = None
        if cp_stage in _USER_RETRY_TARGETS and cp_stage != TaskStage.INIT:
            if cp_stage == TaskStage.OUTLINE_GENERATED:
                return cp_stage, {
                    "awaiting_outline_confirm": True,
                    "message": "大纲已生成，请确认后继续",
                }
            if cp_stage == TaskStage.THEME_DRAFTED:
                return TaskStage.SLIDE_PLANNING, {"message": "正在规划幻灯片页面结构"}
            if cp_stage in {TaskStage.SLIDE_PLANNING, TaskStage.STYLE_CONFIRMED}:
                return TaskStage.SLIDE_PLANNING, {"message": "正在规划幻灯片页面结构"}

    return TaskStage.INIT, {}
