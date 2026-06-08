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

# Statuses where the task is actively generating slides; new messages are blocked
GENERATING_STATUSES = frozenset(
    {
        "slide_planning",
        "asset_matching",
        "generating_html",
        "verifying",
        "regenerating",
    }
)

# Statuses where the agent pipeline is already running (pre-outline stages)
_AGENT_RUNNING_STATUSES = frozenset(
    {
        "understanding",
        "clarifying",
        "planning",
        "collecting",
        "summarizing",
        "outlining",
    }
)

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
    Agent is started when task is in 'created' or 'awaiting_outline_confirm' status.
    """
    task = await session.get(Task, task_id)
    if task is None:
        return None, None

    if task.status in GENERATING_STATUSES:
        return None, "任务正在生成中，请稍后再发送"

    if task.status in _AGENT_RUNNING_STATUSES:
        if _is_stale_agent(task):
            task.status = "created"
            await session.commit()
            await session.refresh(task)
        else:
            return None, "Agent 正在处理中，请稍候"

    message = Message(task_id=task_id, role="user", content=content)
    session.add(message)
    await session.commit()
    await session.refresh(message)

    current_status = task.status

    # Trigger agent pipeline for fresh tasks or if user sends another message
    # after outline confirmation (future re-runs are not part of T-010 scope).
    if current_status in ("created", "failed"):
        from src.services.agent_service import start_agent_task

        start_agent_task(task_id, content)
        current_status = "understanding"

    return (
        SendMessageResponse(
            message=SendMessageItemResponse(
                id=message.id,
                role=message.role,
                content=message.content,
                created_at=format_datetime(message.created_at),
            ),
            task_status=current_status,
            ui_step=status_to_ui_step(current_status),
        ),
        None,
    )
