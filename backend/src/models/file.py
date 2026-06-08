"""File upload API schemas aligned with docs/api-contracts.md."""

from __future__ import annotations

from pydantic import BaseModel


class UploadedFileResponse(BaseModel):
    id: str
    task_id: str
    filename: str
    mime_type: str
    size_bytes: int
    file_path: str
    created_at: str


class UploadedFilesListResponse(BaseModel):
    items: list[UploadedFileResponse]
