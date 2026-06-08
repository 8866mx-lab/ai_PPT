"""Slide API schemas aligned with docs/api-contracts.md."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class SlideListItem(BaseModel):
    id: str
    index: int
    title: str
    html_code: str
    verify_status: str
    updated_at: str


class SlidesListData(BaseModel):
    items: list[SlideListItem]
    total: int


class SlideDetailData(BaseModel):
    id: str
    task_id: str
    index: int
    title: str
    html_code: str
    slide_plan: dict[str, Any] | None
    assets: dict[str, Any] | None
    verify_status: str
    created_at: str
    updated_at: str


class SlideRegenerateRequest(BaseModel):
    instruction: str


class SlideRegenerateData(BaseModel):
    index: int
    status: str
    ui_step: int
