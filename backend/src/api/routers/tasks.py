"""Task CRUD, messages, file upload, SSE stream, plan-steps, evidence,
outline management, slide generation, and regeneration routes."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncGenerator
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from pycore.api.responses import APIResponse, success_response
from src.api.deps import get_db
from src.models.agent import EvidenceData, PlanStepItem, PlanStepsListResponse
from src.models.file import UploadedFileResponse, UploadedFilesListResponse
from src.models.message import (
    MessagesListResponse,
    SendMessageRequest,
    SendMessageResponse,
)
from src.models.outline import (
    OutlineConfirmData,
    OutlineData,
    OutlinePageItem,
    OutlineUpdateData,
    OutlineUpdateRequest,
)
from src.models.slide import (
    SlideDetailData,
    SlideListItem,
    SlideRegenerateData,
    SlideRegenerateRequest,
    SlidesListData,
)
from src.models.task import (
    TaskCreateRequest,
    TaskCreateResponse,
    TaskDeleteResponse,
    TaskDetailResponse,
    TaskListResponse,
)
from src.models.confirmation import (
    ConfirmActionResponse,
    SubmitClarificationRequest,
    UpdateOutlineRequest,
    UpdateThemeRequest,
)
from src.services import agent_service, file_service, message_service, slide_service, task_service
from src.services import confirmation_service
from src.workflow.groups import is_outline_locked
from src.workflow.service import ensure_outline_ready_for_confirm, task_stage, transition_task
from src.workflow.stages import TaskStage, legacy_status_for_stage

router = APIRouter(prefix="/tasks", tags=["tasks"])

_SSE_KEEPALIVE_SECONDS = 15


@router.get("", response_model=APIResponse[TaskListResponse])
async def list_tasks(
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
) -> APIResponse[TaskListResponse]:
    """List tasks with optional keyword filter and pagination."""
    data = await task_service.list_tasks(
        session,
        keyword=keyword,
        page=page,
        page_size=page_size,
    )
    return success_response(data)


@router.post("", response_model=APIResponse[TaskCreateResponse])
async def create_task(
    body: TaskCreateRequest,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[TaskCreateResponse]:
    """Create a new task."""
    data = await task_service.create_task(session, title=body.title)
    return success_response(data)


@router.get("/{task_id}", response_model=None)
async def get_task(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[TaskDetailResponse] | JSONResponse:
    """Get task detail by id."""
    data = await task_service.get_task(session, task_id)
    if data is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    return success_response(data)


@router.delete("/{task_id}", response_model=APIResponse[TaskDeleteResponse])
async def delete_task(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[TaskDeleteResponse]:
    """Delete task and cascade related records."""
    data = await task_service.delete_task(session, task_id)
    return success_response(data)


@router.get("/{task_id}/messages", response_model=None)
async def list_messages(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[MessagesListResponse] | JSONResponse:
    data = await message_service.list_messages(session, task_id)
    if data is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    return success_response(data)


@router.post("/{task_id}/messages", response_model=None)
async def send_message(
    task_id: str,
    body: SendMessageRequest,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[SendMessageResponse] | JSONResponse:
    data, conflict = await message_service.send_message(session, task_id, body.content)
    if conflict:
        return JSONResponse(
            status_code=409,
            content={"code": 409, "message": conflict, "data": None},
        )
    if data is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    return success_response(data)


@router.get("/{task_id}/files", response_model=None)
async def list_files(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[UploadedFilesListResponse] | JSONResponse:
    data = await file_service.list_files(session, task_id)
    if data is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    return success_response(data)


@router.post("/{task_id}/files", response_model=None)
async def upload_file(
    task_id: str,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_db),
) -> APIResponse[UploadedFileResponse] | JSONResponse:
    content = await file.read()
    mime_type = file.content_type or "application/octet-stream"
    data, error, status = await file_service.upload_file(
        session,
        task_id,
        filename=file.filename or "upload.bin",
        mime_type=mime_type,
        content=content,
    )
    if error:
        return JSONResponse(
            status_code=status or 400,
            content={"code": status or 400, "message": error, "data": None},
        )
    assert data is not None
    return success_response(data)


@router.get("/{task_id}/snapshot", response_model=None)
async def get_task_snapshot(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    from src.workflow.orchestrator import get_task_snapshot as load_snapshot
    from src.workflow.orchestrator import resume_stalled_task

    snap = await load_snapshot(session, task_id)
    if snap is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )

    # Self-heal: if the task stalled mid-flight in an active stage with no worker
    # (server reload / crash / GC'd background task), re-kick it when the workspace
    # is polled. Idempotent and debounced; never blocks the snapshot read.
    with contextlib.suppress(Exception):
        await resume_stalled_task(task_id)

    return success_response({"snapshot": snap.model_dump()})


@router.get("/{task_id}/events", response_model=None)
async def list_task_events(
    task_id: str,
    after_sequence: int = Query(default=0, ge=0),
    limit: int = Query(default=200, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    from src.db.models import Task
    from src.workflow.events import list_events

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    records = await list_events(session, task_id, after_sequence=after_sequence, limit=limit)
    items = [r.to_dict() for r in records]
    last_seq = items[-1]["sequence"] if items else after_sequence
    return success_response({"items": items, "lastSequence": last_seq})


@router.post("/{task_id}/pause", response_model=None)
async def pause_task_route(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    from src.workflow.orchestrator import pause_task

    ok = await pause_task(session, task_id)
    if not ok:
        return JSONResponse(
            status_code=422,
            content={"code": 422, "message": "无法暂停任务", "data": None},
        )
    return success_response({"ok": True, "taskId": task_id, "currentStage": "PAUSED"})


@router.post("/{task_id}/resume", response_model=None)
async def resume_task_route(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    from src.workflow.orchestrator import resume_task

    ok = await resume_task(session, task_id)
    if not ok:
        return JSONResponse(
            status_code=422,
            content={"code": 422, "message": "无法恢复任务", "data": None},
        )
    return success_response({"ok": True, "taskId": task_id})


@router.post("/{task_id}/cancel", response_model=None)
async def cancel_task_route(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    from src.workflow.orchestrator import cancel_task

    ok = await cancel_task(session, task_id)
    if not ok:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    return success_response({"ok": True, "taskId": task_id, "currentStage": "CANCELLED"})


@router.post("/{task_id}/retry", response_model=None)
async def retry_task_route(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    from src.workflow.orchestrator import retry_failed_stage

    ok, err_msg = await retry_failed_stage(session, task_id)
    if not ok:
        return JSONResponse(
            status_code=422,
            content={"code": 422, "message": err_msg or "任务不在可重试状态", "data": None},
        )
    return success_response({"ok": True, "taskId": task_id, "currentStage": "INIT"})


@router.post("/{task_id}/continue", response_model=None)
async def continue_task_route(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    from src.workflow.orchestrator import continue_task_generation

    ok, err_msg = await continue_task_generation(session, task_id)
    if not ok:
        return JSONResponse(
            status_code=422,
            content={"code": 422, "message": err_msg or "无法继续生成", "data": None},
        )
    return success_response({"ok": True, "taskId": task_id})


@router.get("/{task_id}/stream", response_model=None)
async def stream_task(
    task_id: str,
    request: Request,
    after_sequence: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db),
) -> StreamingResponse | JSONResponse:
    """SSE endpoint: snapshot first, then replay + live workflow events.

    Query ``after_sequence`` for reconnect catch-up (deduped by sequence).
    """
    from src.db.models import Task
    from src.workflow.events import EVENT_SNAPSHOT, list_events
    from src.workflow.orchestrator import get_task_snapshot as load_snapshot

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )

    snapshot = await load_snapshot(session, task_id)
    replay = await list_events(session, task_id, after_sequence=after_sequence)

    async def _generate() -> AsyncGenerator[str, None]:
        if snapshot is not None:
            snap_data = json.dumps({"snapshot": snapshot.model_dump()}, ensure_ascii=False)
            yield f"event: {EVENT_SNAPSHOT}\ndata: {snap_data}\n\n"

        seen: set[int] = set()
        for record in replay:
            if record.sequence in seen:
                continue
            seen.add(record.sequence)
            data_str = json.dumps(record.to_dict(), ensure_ascii=False)
            yield f"event: workflow\ndata: {data_str}\n\n"

        last_seen = max(seen) if seen else after_sequence
        q = agent_service.subscribe_task_stream(task_id)
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    payload = await asyncio.wait_for(
                        q.get(), timeout=_SSE_KEEPALIVE_SECONDS
                    )
                except TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if payload is None:
                    break
                event_type = payload.get("event", "message")
                data = payload.get("data", {})
                if event_type == "workflow":
                    seq = data.get("sequence")
                    if isinstance(seq, int) and seq <= last_seen:
                        continue
                    if isinstance(seq, int):
                        last_seen = max(last_seen, seq)
                data_str = json.dumps(data, ensure_ascii=False)
                yield f"event: {event_type}\ndata: {data_str}\n\n"
        finally:
            agent_service.unsubscribe_task_stream(task_id, q)

    return StreamingResponse(
        _generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{task_id}/plan-steps", response_model=None)
async def list_plan_steps(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[PlanStepsListResponse] | JSONResponse:
    """Return Planner task steps for *task_id*."""
    from sqlalchemy import select

    from src.db.models import Task, TaskPlanStep

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    stmt = (
        select(TaskPlanStep)
        .where(TaskPlanStep.task_id == task_id)
        .order_by(TaskPlanStep.step_index)
    )
    step_rows = (await session.scalars(stmt)).all()
    items = [
        PlanStepItem(
            id=r.id,
            step_index=r.step_index,
            name=r.name,
            description=r.description,
            status=r.status,
        )
        for r in step_rows
    ]
    return success_response(PlanStepsListResponse(items=items))


@router.get("/{task_id}/evidence", response_model=None)
async def get_evidence(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[EvidenceData] | JSONResponse:
    """Return evidence summary and sources for *task_id*."""
    from sqlalchemy import select

    from src.db.models import EvidenceSource, Task
    from src.models.agent import EvidenceSourceItem, EvidenceSummaryPoint

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    stmt = select(EvidenceSource).where(EvidenceSource.task_id == task_id)
    ev_rows = (await session.scalars(stmt)).all()

    summary_rows = [r for r in ev_rows if r.title == "归纳摘要"]
    source_rows = [r for r in ev_rows if r.title != "归纳摘要"]

    summary_points: list[EvidenceSummaryPoint] = []
    for r in summary_rows:
        for text in r.summary.split("; "):
            text = text.strip()
            if text:
                summary_points.append(
                    EvidenceSummaryPoint(text=text, source="归纳摘要", confidence=0.85)
                )

    sources = [
        EvidenceSourceItem(
            id=r.id,
            type=r.type,
            title=r.title,
            summary=r.summary,
            source_url=r.source_url,
            file_path=r.file_path,
        )
        for r in source_rows
    ]
    return success_response(EvidenceData(summary_points=summary_points, sources=sources))


# ---------------------------------------------------------------------------
# Outline routes (T-011)
# ---------------------------------------------------------------------------


@router.get("/{task_id}/outline", response_model=None)
async def get_outline(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[OutlineData] | JSONResponse:
    """Return the outline pages for *task_id*."""
    from sqlalchemy import select

    from src.db.models import OutlinePage, Task

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    stmt = (
        select(OutlinePage)
        .where(OutlinePage.task_id == task_id)
        .order_by(OutlinePage.sort_order, OutlinePage.index)
    )
    rows = (await session.scalars(stmt)).all()
    pages = [
        OutlinePageItem(
            id=r.id,
            index=r.index,
            title=r.title,
            bullet_points=list(r.bullet_points) if r.bullet_points else [],
            sort_order=r.sort_order,
        )
        for r in rows
    ]
    return success_response(OutlineData(pages=pages))


@router.put("/{task_id}/outline", response_model=None)
async def update_outline(
    task_id: str,
    body: OutlineUpdateRequest,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[OutlineUpdateData] | JSONResponse:
    """Update outline pages (drag-sort, add/remove/edit).

    Returns 409 if the outline has already been confirmed.
    """
    from sqlalchemy import delete

    from src.db.models import OutlinePage, Task

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    if is_outline_locked(task_stage(task)):
        return JSONResponse(
            status_code=409,
            content={"code": 409, "message": "大纲已确认，不可编辑", "data": None},
        )

    # Delete existing pages and replace with submitted pages
    await session.execute(
        delete(OutlinePage).where(OutlinePage.task_id == task_id)
    )
    for page in body.pages:
        session.add(
            OutlinePage(
                id=page.id if page.id else str(__import__("uuid").uuid4()),
                task_id=task_id,
                index=page.index,
                title=page.title,
                bullet_points=page.bullet_points,
                sort_order=page.sort_order,
            )
        )
    await session.commit()
    return success_response(OutlineUpdateData(updated=True))


@router.post("/{task_id}/outline/confirm", response_model=None)
async def confirm_outline(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[OutlineConfirmData] | JSONResponse:
    """Confirm outline — schedules theme node only (no batch slide generation)."""
    result = await confirmation_service.confirm_outline(session, task_id)
    if not result.ok:
        return JSONResponse(
            status_code=422,
            content={"code": 422, "message": result.message, "data": None},
        )
    confirmed_at = datetime.now(UTC).isoformat()
    legacy = legacy_status_for_stage(TaskStage.OUTLINE_CONFIRMED)
    return success_response(
        OutlineConfirmData(
            status=legacy,
            ui_step=4,
            confirmed_at=confirmed_at,
        )
    )


@router.get("/{task_id}/clarification", response_model=None)
async def get_clarification_form(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    from src.db.models import Task
    from src.services.pipeline.clarify import load_clarification_form
    from src.workflow.artifact_store import load_artifact
    from src.workflow.clarify_scoring import build_requirement_summary
    from src.workflow.schemas.artifacts import ClarificationForm, TaskBrief

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(status_code=404, content={"code": 404, "message": "任务不存在", "data": None})

    form = await load_clarification_form(session, task_id)
    brief = await load_artifact(session, task_id, "brief", version=0, model=TaskBrief)
    if form is None and brief is not None:
        from src.services.pipeline.clarify import ensure_guide_mode_on_form
        from src.workflow.clarify_scoring import build_requirement_summary
        from src.workflow.schemas.artifacts import RequirementSummaryItem

        summary = [RequirementSummaryItem.model_validate(x) for x in build_requirement_summary(brief)]
        form = ClarificationForm(summary=summary, skipped=True)
        form = await ensure_guide_mode_on_form(session, task_id, form)
    if form is None:
        return JSONResponse(status_code=404, content={"code": 404, "message": "澄清表单不存在", "data": None})

    return success_response(
        {
            "form": form.model_dump(by_alias=True),
            "brief": brief.model_dump(by_alias=True) if brief else None,
        }
    )


@router.put("/{task_id}/brief", response_model=None)
async def update_task_brief(
    task_id: str,
    body: SubmitClarificationRequest,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    from src.db.models import Task
    from src.services.pipeline.clarify import apply_clarification_answers

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(status_code=404, content={"code": 404, "message": "任务不存在", "data": None})

    brief = await apply_clarification_answers(session, task_id, body.answers)
    await session.commit()
    return success_response({"ok": True, "brief": brief.model_dump(by_alias=True)})


@router.post("/{task_id}/clarification/submit", response_model=None)
async def submit_clarification(
    task_id: str,
    body: SubmitClarificationRequest,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[ConfirmActionResponse] | JSONResponse:
    result = await confirmation_service.submit_clarification(
        session, task_id, body.answers, submit_mode=body.submit_mode or "manual"
    )
    if not result.ok:
        return JSONResponse(status_code=422, content={"code": 422, "message": result.message, "data": None})
    return success_response(
        ConfirmActionResponse(
            ok=True,
            taskId=task_id,
            currentStage=result.current_stage,
            idempotent=result.idempotent,
            message=result.message,
        )
    )


@router.post("/{task_id}/requirements/confirm", response_model=None)
async def confirm_requirements(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[ConfirmActionResponse] | JSONResponse:
    result = await confirmation_service.confirm_requirements(session, task_id)
    if not result.ok:
        return JSONResponse(status_code=422, content={"code": 422, "message": result.message, "data": None})
    return success_response(
        ConfirmActionResponse(ok=True, taskId=task_id, currentStage=result.current_stage, idempotent=result.idempotent)
    )


@router.put("/{task_id}/outline/deck", response_model=None)
async def update_outline_deck(
    task_id: str,
    body: UpdateOutlineRequest,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[ConfirmActionResponse] | JSONResponse:
    result = await confirmation_service.update_outline_deck(session, task_id, body.outline)
    if not result.ok:
        return JSONResponse(status_code=409, content={"code": 409, "message": result.message, "data": None})
    return success_response(
        ConfirmActionResponse(ok=True, taskId=task_id, currentStage=result.current_stage, message=result.message)
    )


@router.post("/{task_id}/theme/confirm", response_model=None)
async def confirm_theme(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[ConfirmActionResponse] | JSONResponse:
    result = await confirmation_service.confirm_theme(session, task_id)
    if not result.ok:
        status = 409 if result.idempotent else 422
        return JSONResponse(status_code=status, content={"code": status, "message": result.message, "data": None})
    return success_response(
        ConfirmActionResponse(ok=True, taskId=task_id, currentStage=result.current_stage, idempotent=result.idempotent)
    )


@router.put("/{task_id}/theme", response_model=None)
async def update_theme(
    task_id: str,
    body: UpdateThemeRequest,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[ConfirmActionResponse] | JSONResponse:
    result = await confirmation_service.update_theme_deck(session, task_id, body.theme)
    if not result.ok:
        return JSONResponse(status_code=409, content={"code": 409, "message": result.message, "data": None})
    return success_response(
        ConfirmActionResponse(ok=True, taskId=task_id, currentStage=result.current_stage, message=result.message)
    )


# ---------------------------------------------------------------------------
# Slide routes (T-012 / T-013)
# ---------------------------------------------------------------------------


@router.get("/{task_id}/slides", response_model=None)
async def list_slides(
    task_id: str,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[SlidesListData] | JSONResponse:
    """Return all slides for *task_id* (right-panel card list)."""
    from sqlalchemy import select

    from src.db.models import Slide, Task

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )
    stmt = select(Slide).where(Slide.task_id == task_id).order_by(Slide.index)
    rows = (await session.scalars(stmt)).all()
    items = [
        SlideListItem(
            id=r.id,
            index=r.index,
            title=r.title,
            html_code=r.html_code,
            verify_status=r.verify_status,
            updated_at=r.updated_at.isoformat() if r.updated_at else "",
        )
        for r in rows
    ]
    return success_response(SlidesListData(items=items, total=len(items)))


@router.get("/{task_id}/slides/{index}", response_model=None)
async def get_slide(
    task_id: str,
    index: int,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[SlideDetailData] | JSONResponse:
    """Return a single slide detail."""
    from sqlalchemy import select

    from src.db.models import Slide

    stmt = select(Slide).where(Slide.task_id == task_id, Slide.index == index)
    slide = (await session.scalars(stmt)).first()
    if slide is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "幻灯片不存在", "data": None},
        )
    return success_response(
        SlideDetailData(
            id=slide.id,
            task_id=slide.task_id,
            index=slide.index,
            title=slide.title,
            html_code=slide.html_code,
            slide_plan=slide.slide_plan,
            assets=slide.assets,
            verify_status=slide.verify_status,
            created_at=slide.created_at.isoformat() if slide.created_at else "",
            updated_at=slide.updated_at.isoformat() if slide.updated_at else "",
        )
    )


@router.post("/{task_id}/slides/{index}/regenerate", response_model=None)
async def regenerate_slide(
    task_id: str,
    index: int,
    body: SlideRegenerateRequest,
    session: AsyncSession = Depends(get_db),
) -> APIResponse[SlideRegenerateData] | JSONResponse:
    """Trigger regeneration of a single slide (T-013).

    Starts the background regeneration pipeline and immediately returns
    {index, status: regenerating, ui_step: 5}.
    """
    from src.db.models import Task

    task = await session.get(Task, task_id)
    if task is None:
        return JSONResponse(
            status_code=404,
            content={"code": 404, "message": "任务不存在", "data": None},
        )

    result = await transition_task(session, task_id, TaskStage.EDITING)
    if not result.ok:
        return JSONResponse(status_code=422, content=result.to_error_dict())

    slide_service.start_slide_regeneration(task_id, index, body.instruction)

    legacy = legacy_status_for_stage(TaskStage.EDITING)
    return success_response(
        SlideRegenerateData(
            index=index,
            status=legacy,
            ui_step=5,
        )
    )
