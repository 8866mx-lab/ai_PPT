"""Task API schemas aligned with docs/api-contracts.md."""

from __future__ import annotations

from pydantic import BaseModel, Field


class TaskCreateRequest(BaseModel):
    title: str = Field(default="未命名任务", max_length=255)


class TaskListItemResponse(BaseModel):
    id: str
    title: str
    scene_type: str
    status: str
    current_stage: str
    ui_step: int
    page_count: int
    slide_count: int
    created_at: str
    updated_at: str


class TaskListResponse(BaseModel):
    items: list[TaskListItemResponse]
    total: int
    page: int
    page_size: int


class TaskCreateResponse(BaseModel):
    id: str
    title: str
    scene_type: str
    status: str
    current_stage: str
    ui_step: int
    page_count: int
    style: str
    audience: str
    created_at: str
    updated_at: str


class TaskDetailResponse(BaseModel):
    id: str
    title: str
    scene_type: str
    status: str
    current_stage: str
    ui_step: int
    page_count: int
    style: str
    audience: str
    current_slide_index: int | None
    progress: float = 0.0
    stage_progress: dict[str, object] = Field(default_factory=dict)
    brief_version: int = 0
    outline_version: int = 0
    theme_version: int = 0
    deck_version: int = 0
    active_run_id: str | None = None
    revision: int = 1
    retry_count: int = 0
    cancel_requested: bool = False
    research_skipped: bool = False
    last_error: dict[str, object] | None = None
    created_at: str
    updated_at: str


class TaskDeleteResponse(BaseModel):
    deleted: bool
