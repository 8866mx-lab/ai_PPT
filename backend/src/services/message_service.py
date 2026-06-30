"""Message business logic."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Message, Task
from src.models.message import (
    MessageItemResponse,
    MessagesListResponse,
    SendMessageItemResponse,
    SendMessageResponse,
)
from src.utils.status_mapping import format_datetime, status_to_ui_step
from src.workflow.groups import is_agent_running, is_generating
from src.workflow.service import task_stage, transition_task
from src.workflow.stages import TaskStage, legacy_status_for_stage
from src.workflow.transitions import TransitionContext

_STALE_AGENT_SECONDS = 120


def _is_stale_agent(task: Task) -> bool:
    """True when agent status has not progressed for too long (likely crashed)."""
    updated = task.updated_at
    if updated is None:
        return False
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=UTC)
    return datetime.now(UTC) - updated > timedelta(seconds=_STALE_AGENT_SECONDS)


def _to_item(message: Message) -> MessageItemResponse:
    return MessageItemResponse(
        id=message.id,
        task_id=message.task_id,
        role=message.role,
        content=message.content,
        created_at=format_datetime(message.created_at),
    )


async def list_messages(session: AsyncSession, task_id: str) -> MessagesListResponse | None:
    task = await session.get(Task, task_id)
    if task is None:
        return None

    stmt = (
        select(Message)
        .where(Message.task_id == task_id)
        .order_by(Message.created_at.asc())
    )
    messages = (await session.scalars(stmt)).all()
    return MessagesListResponse(items=[_to_item(m) for m in messages])


async def send_message(
    session: AsyncSession,
    task_id: str,
    content: str,
) -> tuple[SendMessageResponse | None, str | None]:
    """Persist user message and optionally trigger the agent pipeline.

    Returns (response, conflict_message).
    conflict_message is set when the task is in a generating state.
    Agent is started when task is in INIT or FAILED_RETRYABLE status.
    """
    task = await session.get(Task, task_id)
    if task is None:
        return None, None

    stage = task_stage(task)

    if is_generating(stage):
        return None, "任务正在生成中，请稍后再发送"

    if is_agent_running(stage):
        if _is_stale_agent(task):
            await transition_task(
                session,
                task_id,
                TaskStage.INIT,
                context=TransitionContext(is_user_retry=True),
            )
            await session.refresh(task)
            stage = task_stage(task)
        else:
            return None, "Agent 正在处理中，请稍候"

    message = Message(task_id=task_id, role="user", content=content)
    session.add(message)
    await session.commit()
    await session.refresh(message)

    current_stage = task_stage(task)

    if current_stage in (TaskStage.INIT, TaskStage.FAILED_RETRYABLE):
        from src.services.agent_service import start_agent_task

        if current_stage == TaskStage.FAILED_RETRYABLE:
            retry_result = await transition_task(
                session,
                task_id,
                TaskStage.INIT,
                context=TransitionContext(is_user_retry=True),
            )
            if not retry_result.ok:
                return None, retry_result.error.message if retry_result.error else "重试失败"

        start_agent_task(task_id, content)
        current_stage = TaskStage.INTENT_PARSED

    legacy = legacy_status_for_stage(current_stage)
    return (
        SendMessageResponse(
            message=SendMessageItemResponse(
                id=message.id,
                role=message.role,
                content=message.content,
                created_at=format_datetime(message.created_at),
            ),
            task_status=legacy,
            ui_step=status_to_ui_step(legacy),
        ),
        None,
    )
