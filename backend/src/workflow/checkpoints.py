"""Workflow checkpoint persistence."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Task, TaskCheckpoint
from src.utils.status_mapping import format_datetime
from src.workflow.events import CHECKPOINT_STAGES
from src.workflow.stages import TaskStage


async def create_checkpoint(
    session: AsyncSession,
    task_id: str,
    *,
    stage: TaskStage | str,
    artifact_refs: dict[str, Any] | None = None,
) -> TaskCheckpoint | None:
    stage_val = stage.value if isinstance(stage, TaskStage) else stage
    if stage_val not in CHECKPOINT_STAGES and not stage_val.startswith("HTML_RENDERING"):
        return None

    task = await session.get(Task, task_id)
    if task is None:
        return None

    row = TaskCheckpoint(
        task_id=task_id,
        stage=stage_val,
        revision=int(task.revision or 1),
        artifact_refs=artifact_refs or {},
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def create_checkpoint_by_task_id(
    task_id: str,
    *,
    stage: TaskStage | str,
    artifact_refs: dict[str, Any] | None = None,
) -> TaskCheckpoint | None:
    from src.db.session import async_session_maker

    async with async_session_maker() as session:
        return await create_checkpoint(session, task_id, stage=stage, artifact_refs=artifact_refs)


async def latest_checkpoint(
    session: AsyncSession,
    task_id: str,
    *,
    stage: str | None = None,
) -> TaskCheckpoint | None:
    stmt = select(TaskCheckpoint).where(TaskCheckpoint.task_id == task_id)
    if stage:
        stmt = stmt.where(TaskCheckpoint.stage == stage)
    stmt = stmt.order_by(TaskCheckpoint.created_at.desc()).limit(1)
    return await session.scalar(stmt)


def checkpoint_to_dict(row: TaskCheckpoint) -> dict[str, Any]:
    return {
        "id": row.id,
        "taskId": row.task_id,
        "stage": row.stage,
        "revision": row.revision,
        "artifactRefs": dict(row.artifact_refs or {}),
        "createdAt": format_datetime(row.created_at),
    }
