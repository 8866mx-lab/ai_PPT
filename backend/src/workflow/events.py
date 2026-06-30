"""Persisted task events + SSE broadcast bridge."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Task, TaskEvent
from src.utils.status_mapping import format_datetime

# Public event types (no model reasoning / secrets)
EVENT_STAGE_STARTED = "stage.started"
EVENT_STAGE_PROGRESS = "stage.progress"
EVENT_STAGE_COMPLETED = "stage.completed"
EVENT_STAGE_FAILED = "stage.failed"
EVENT_TOOL_STARTED = "tool.started"
EVENT_TOOL_COMPLETED = "tool.completed"
EVENT_CLARIFY_TRACE = "clarify.trace"
EVENT_CLARIFY_ERROR = "clarify.error"
# RESERVED — constant defined for future use; emit_event() does not emit this type yet.
EVENT_ARTIFACT_CREATED = "artifact.created"
EVENT_CONFIRMATION_REQUIRED = "confirmation.required"
EVENT_TASK_PAUSED = "task.paused"
EVENT_TASK_RESUMED = "task.resumed"
EVENT_TASK_CANCELLED = "task.cancelled"
EVENT_SNAPSHOT = "task.snapshot"

# Agent Timeline (user-visible; no prompts / CoT)
EVENT_AGENT_NARRATION = "agent.narration"
EVENT_AGENT_PLAN = "agent.plan"
EVENT_AGENT_PLAN_STEP = "agent.plan.step"
EVENT_AGENT_SEARCH = "agent.search"
EVENT_AGENT_READ = "agent.read"
EVENT_AGENT_SUMMARY = "agent.summary"
EVENT_AGENT_PRESENTATION = "agent.presentation"
EVENT_AGENT_VERIFY_ISSUE = "agent.verify.issue"

CHECKPOINT_STAGES = frozenset(
    {
        "REQUIREMENT_CONFIRMED",
        "EVIDENCE_READY",
        "OUTLINE_GENERATED",
        "OUTLINE_CONFIRMED",
        "THEME_DRAFTED",
        "STYLE_CONFIRMED",
        "PREVIEW_READY",
    }
)


@dataclass(frozen=True)
class AgentEventRecord:
    event_id: str
    task_id: str
    run_id: str | None
    sequence: int
    stage: str
    type: str
    label: str
    progress: float | None
    public_payload: dict[str, Any]
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "eventId": self.event_id,
            "taskId": self.task_id,
            "runId": self.run_id,
            "sequence": self.sequence,
            "stage": self.stage,
            "type": self.type,
            "label": self.label,
            "progress": self.progress,
            "publicPayload": self.public_payload,
            "createdAt": self.created_at,
        }


def _to_record(row: TaskEvent) -> AgentEventRecord:
    return AgentEventRecord(
        event_id=row.id,
        task_id=row.task_id,
        run_id=row.run_id,
        sequence=row.sequence,
        stage=row.stage,
        type=row.type,
        label=row.label,
        progress=row.progress,
        public_payload=dict(row.public_payload or {}),
        created_at=format_datetime(row.created_at),
    )


async def emit_event(
    session: AsyncSession,
    task_id: str,
    *,
    event_type: str,
    stage: str,
    label: str = "",
    progress: float | None = None,
    public_payload: dict[str, Any] | None = None,
    run_id: str | None = None,
    idempotency_key: str | None = None,
) -> AgentEventRecord | None:
    """Persist event with monotonic sequence; dedupe by idempotency_key."""
    if idempotency_key:
        existing = await session.scalar(
            select(TaskEvent).where(TaskEvent.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return _to_record(existing)

    task = await session.get(Task, task_id)
    if task is None:
        return None

    next_seq = int(task.last_event_sequence or 0) + 1
    event_id = str(uuid.uuid4())
    row = TaskEvent(
        id=event_id,
        task_id=task_id,
        run_id=run_id,
        sequence=next_seq,
        stage=stage,
        type=event_type,
        label=label,
        progress=progress,
        public_payload=public_payload or {},
        idempotency_key=idempotency_key,
    )
    session.add(row)
    await session.execute(
        update(Task).where(Task.id == task_id).values(last_event_sequence=next_seq)
    )
    await session.commit()
    await session.refresh(row)

    record = _to_record(row)
    await _broadcast_workflow_event(task_id, record)
    return record


async def emit_event_by_task_id(
    task_id: str,
    **kwargs: Any,
) -> AgentEventRecord | None:
    from src.db.session import async_session_maker

    async with async_session_maker() as session:
        return await emit_event(session, task_id, **kwargs)


async def list_events(
    session: AsyncSession,
    task_id: str,
    *,
    after_sequence: int = 0,
    limit: int = 500,
) -> list[AgentEventRecord]:
    stmt = (
        select(TaskEvent)
        .where(TaskEvent.task_id == task_id, TaskEvent.sequence > after_sequence)
        .order_by(TaskEvent.sequence.asc())
        .limit(limit)
    )
    rows = (await session.scalars(stmt)).all()
    return [_to_record(r) for r in rows]


async def _broadcast_workflow_event(task_id: str, record: AgentEventRecord) -> None:
    from src.services.agent_service import _broadcast

    await _broadcast(task_id, "workflow", record.to_dict())
