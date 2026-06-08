"""File upload business logic."""

from __future__ import annotations

import re
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import BACKEND_DIR
from src.db.models import EvidenceSource, Task, UploadedFile
from src.models.file import UploadedFileResponse, UploadedFilesListResponse
from src.services.file_parser import parse_file_content
from src.utils.status_mapping import format_datetime

UPLOADS_ROOT = BACKEND_DIR / "uploads"
MAX_FILES_PER_TASK = 5

ALLOWED_MIME_TYPES = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    }
)


def is_allowed_mime(mime_type: str) -> bool:
    if mime_type in ALLOWED_MIME_TYPES:
        return True
    return mime_type.startswith("image/")


def _safe_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r'[<>:"/\\|?*]', "_", base).strip()
    return cleaned or "upload.bin"


def _to_response(row: UploadedFile) -> UploadedFileResponse:
    return UploadedFileResponse(
        id=row.id,
        task_id=row.task_id,
        filename=row.filename,
        mime_type=row.mime_type,
        size_bytes=row.size_bytes,
        file_path=row.file_path,
        created_at=format_datetime(row.created_at),
    )


async def list_files(session: AsyncSession, task_id: str) -> UploadedFilesListResponse | None:
    task = await session.get(Task, task_id)
    if task is None:
        return None

    stmt = (
        select(UploadedFile)
        .where(UploadedFile.task_id == task_id)
        .order_by(UploadedFile.created_at.asc())
    )
    rows = (await session.scalars(stmt)).all()
    return UploadedFilesListResponse(items=[_to_response(r) for r in rows])


async def upload_file(
    session: AsyncSession,
    task_id: str,
    *,
    filename: str,
    mime_type: str,
    content: bytes,
) -> tuple[UploadedFileResponse | None, str | None, int | None]:
    """Return (data, error_message, http_status)."""
    task = await session.get(Task, task_id)
    if task is None:
        return None, "任务不存在", 404

    if not is_allowed_mime(mime_type):
        return None, "不支持的文件类型", 400

    count_stmt = (
        select(func.count())
        .select_from(UploadedFile)
        .where(UploadedFile.task_id == task_id)
    )
    existing_count = int((await session.scalar(count_stmt)) or 0)
    if existing_count >= MAX_FILES_PER_TASK:
        return None, "单任务最多上传 5 个文件", 400

    safe_name = _safe_filename(filename)
    task_dir = UPLOADS_ROOT / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    dest = task_dir / safe_name
    dest.write_bytes(content)

    relative_path = f"uploads/{task_id}/{safe_name}"
    uploaded = UploadedFile(
        task_id=task_id,
        filename=safe_name,
        file_path=relative_path,
        mime_type=mime_type,
        size_bytes=len(content),
    )
    session.add(uploaded)

    title, summary = parse_file_content(dest, mime_type, safe_name)
    session.add(
        EvidenceSource(
            task_id=task_id,
            type="file_parse",
            title=title,
            summary=summary,
            file_path=relative_path,
        )
    )

    await session.commit()
    await session.refresh(uploaded)
    return _to_response(uploaded), None, None
