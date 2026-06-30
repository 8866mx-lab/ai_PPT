"""Database-backed execution lease to prevent duplicate stage runs."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Task

LEASE_TTL_SECONDS = 300


def _utcnow() -> datetime:
    """Naive UTC for SQLite (stores datetimes without tzinfo)."""
    return datetime.now(UTC).replace(tzinfo=None)


async def acquire_lease(
    session: AsyncSession,
    task_id: str,
    *,
    owner: str,
    stage: str,
    ttl_seconds: int = LEASE_TTL_SECONDS,
) -> bool:
    """Atomically acquire lease if free or expired."""
    now = _utcnow()
    expires = now + timedelta(seconds=ttl_seconds)
    result = await session.execute(
        update(Task)
        .where(
            Task.id == task_id,
            or_(
                Task.lease_owner.is_(None),
                Task.lease_expires_at.is_(None),
                Task.lease_expires_at < now,
            ),
        )
        .values(
            lease_owner=owner,
            lease_expires_at=expires,
            running_stage=stage,
        )
        .execution_options(synchronize_session=False)
    )
    await session.commit()
    return bool(result.rowcount and result.rowcount > 0)


async def release_lease(
    session: AsyncSession,
    task_id: str,
    *,
    owner: str,
) -> None:
    task = await session.get(Task, task_id)
    if task is None or task.lease_owner != owner:
        return
    await session.execute(
        update(Task)
        .where(Task.id == task_id, Task.lease_owner == owner)
        .values(lease_owner=None, lease_expires_at=None, running_stage=None)
        .execution_options(synchronize_session=False)
    )
    await session.commit()


async def renew_lease(
    session: AsyncSession,
    task_id: str,
    *,
    owner: str,
    ttl_seconds: int = LEASE_TTL_SECONDS,
) -> bool:
    expires = _utcnow() + timedelta(seconds=ttl_seconds)
    result = await session.execute(
        update(Task)
        .where(Task.id == task_id, Task.lease_owner == owner)
        .values(lease_expires_at=expires)
        .execution_options(synchronize_session=False)
    )
    await session.commit()
    return bool(result.rowcount and result.rowcount > 0)
