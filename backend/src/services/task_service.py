"""Task CRUD business logic."""

from __future__ import annotations

from sqlalchemy import ScalarSelect, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import Slide, Task
from src.models.task import (
    TaskCreateResponse,
    TaskDeleteResponse,
    TaskDetailResponse,
    TaskListItemResponse,
    TaskListResponse,
)
from src.utils.status_mapping import format_datetime, status_to_ui_step


def _slide_count_subquery() -> ScalarSelect[int]:
    return (
        select(func.count(Slide.id))
        .where(Slide.task_id == Task.id)
        .correlate(Task)
        .scalar_subquery()
    )


def _to_list_item(task: Task, slide_count: int) -> TaskListItemResponse:
    return TaskListItemResponse(
        id=task.id,
        title=task.title,
        scene_type=task.scene_type,
        status=task.status,
        ui_step=status_to_ui_step(task.status),
        page_count=task.page_count,
        slide_count=slide_count,
        created_at=format_datetime(task.created_at),
        updated_at=format_datetime(task.updated_at),
    )


def _to_create_response(task: Task) -> TaskCreateResponse:
    return TaskCreateResponse(
        id=task.id,
        title=task.title,
        scene_type=task.scene_type,
        status=task.status,
        ui_step=status_to_ui_step(task.status),
        page_count=task.page_count,
        style=task.style,
        audience=task.audience,
        created_at=format_datetime(task.created_at),
        updated_at=format_datetime(task.updated_at),
    )


def _to_detail_response(task: Task, slide_count: int) -> TaskDetailResponse:
    current_slide_index: int | None = None
    if slide_count > 0 and task.slides:
        pending = [s.index for s in task.slides if s.verify_status != "pass"]
        current_slide_index = (
            min(pending) if pending else max(s.index for s in task.slides)
        )

    return TaskDetailResponse(
        id=task.id,
        title=task.title,
        scene_type=task.scene_type,
        status=task.status,
        ui_step=status_to_ui_step(task.status),
        page_count=task.page_count,
        style=task.style,
        audience=task.audience,
        current_slide_index=current_slide_index,
        created_at=format_datetime(task.created_at),
        updated_at=format_datetime(task.updated_at),
    )


async def list_tasks(
    session: AsyncSession,
    *,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> TaskListResponse:
    slide_count_expr = _slide_count_subquery()
    filters = []
    if keyword and keyword.strip():
        filters.append(Task.title.ilike(f"%{keyword.strip()}%"))

    count_stmt = select(func.count()).select_from(Task)
    if filters:
        count_stmt = count_stmt.where(*filters)
    total = int((await session.scalar(count_stmt)) or 0)

    offset = max(page - 1, 0) * page_size
    stmt = (
        select(Task, slide_count_expr.label("slide_count"))
        .where(*filters)
        .order_by(Task.updated_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    rows = (await session.execute(stmt)).all()

    items = [
        _to_list_item(task, int(slide_count or 0))
        for task, slide_count in rows
    ]
    return TaskListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )


async def create_task(
    session: AsyncSession,
    *,
    title: str = "未命名任务",
) -> TaskCreateResponse:
    task = Task(title=title or "未命名任务")
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return _to_create_response(task)


async def get_task(session: AsyncSession, task_id: str) -> TaskDetailResponse | None:
    from sqlalchemy.orm import selectinload

    stmt = (
        select(Task)
        .where(Task.id == task_id)
        .options(selectinload(Task.slides))
    )
    task = await session.scalar(stmt)
    if task is None:
        return None

    return _to_detail_response(task, len(task.slides))


async def delete_task(session: AsyncSession, task_id: str) -> TaskDeleteResponse:
    task = await session.get(Task, task_id)
    if task is None:
        return TaskDeleteResponse(deleted=False)

    await session.delete(task)
    await session.commit()
    return TaskDeleteResponse(deleted=True)
