"""Outline API schemas aligned with docs/api-contracts.md."""

from __future__ import annotations

from pydantic import BaseModel


class OutlinePageItem(BaseModel):
    id: str
    index: int
    title: str
    bullet_points: list[str]
    sort_order: int


class OutlineData(BaseModel):
    pages: list[OutlinePageItem]


class OutlinePageInput(BaseModel):
    id: str = ""
    index: int
    title: str
    bullet_points: list[str] = []
    sort_order: int


class OutlineUpdateRequest(BaseModel):
    pages: list[OutlinePageInput]


class OutlineUpdateData(BaseModel):
    updated: bool


class OutlineConfirmData(BaseModel):
    status: str
    ui_step: int
    confirmed_at: str
