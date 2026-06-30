"""Versioned artifact persistence and pinned-version reads."""

from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Task, TaskArtifact

T = TypeVar("T", bound=BaseModel)


async def save_artifact(
    session: AsyncSession,
    task_id: str,
    artifact_type: str,
    payload: dict[str, Any] | BaseModel,
    *,
    version: int,
    slide_index: int | None = None,
    confirmed: bool = False,
) -> TaskArtifact:
    from sqlalchemy import delete

    data = payload.model_dump(by_alias=True) if isinstance(payload, BaseModel) else dict(payload)
    stmt = delete(TaskArtifact).where(
        TaskArtifact.task_id == task_id,
        TaskArtifact.artifact_type == artifact_type,
        TaskArtifact.version == version,
    )
    if slide_index is not None:
        stmt = stmt.where(TaskArtifact.slide_index == slide_index)
    else:
        stmt = stmt.where(TaskArtifact.slide_index.is_(None))
    await session.execute(stmt)
    row = TaskArtifact(
        task_id=task_id,
        artifact_type=artifact_type,
        version=version,
        slide_index=slide_index,
        payload_ref=data,
        confirmed=confirmed,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def load_artifact(
    session: AsyncSession,
    task_id: str,
    artifact_type: str,
    *,
    version: int | None = None,
    slide_index: int | None = None,
    model: type[T] | None = None,
) -> T | dict[str, Any] | None:
    stmt = select(TaskArtifact).where(
        TaskArtifact.task_id == task_id,
        TaskArtifact.artifact_type == artifact_type,
    )
    if version is not None:
        stmt = stmt.where(TaskArtifact.version == version)
    if slide_index is not None:
        stmt = stmt.where(TaskArtifact.slide_index == slide_index)
    stmt = stmt.order_by(TaskArtifact.version.desc()).limit(1)
    row = await session.scalar(stmt)
    if row is None:
        return None
    data = dict(row.payload_ref or {})
    if model is not None:
        return model.model_validate(data)
    return data


async def get_pinned_versions(session: AsyncSession, task_id: str) -> dict[str, int]:
    task = await session.get(Task, task_id)
    if task is None:
        return {"brief": 0, "outline": 0, "theme": 0, "deck": 0}
    return {
        "brief": int(task.brief_version or 0),
        "outline": int(task.outline_version or 0),
        "theme": int(task.theme_version or 0),
        "deck": int(task.deck_version or 0),
    }


async def load_pinned(
    session: AsyncSession,
    task_id: str,
    artifact_type: str,
    model: type[T],
) -> T | None:
    versions = await get_pinned_versions(session, task_id)
    key = artifact_type if artifact_type != "brief" else "brief"
    ver = versions.get(key, 0)
    if ver < 1:
        return None
    result = await load_artifact(session, task_id, artifact_type, version=ver, model=model)
    return result  # type: ignore[return-value]


async def save_artifact_by_task_id(
    task_id: str,
    artifact_type: str,
    payload: dict[str, Any] | BaseModel,
    **kwargs: Any,
) -> TaskArtifact:
    from src.db.session import async_session_maker

    async with async_session_maker() as session:
        return await save_artifact(session, task_id, artifact_type, payload, **kwargs)
