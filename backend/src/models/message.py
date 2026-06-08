"""Message API schemas aligned with docs/api-contracts.md."""

from __future__ import annotations

from pydantic import BaseModel, Field


class MessageItemResponse(BaseModel):
    id: str
    task_id: str
    role: str
    content: str
    created_at: str


class MessagesListResponse(BaseModel):
    items: list[MessageItemResponse]


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1)


class SendMessageItemResponse(BaseModel):
    id: str
    role: str
    content: str
    created_at: str


class SendMessageResponse(BaseModel):
    message: SendMessageItemResponse
    task_status: str
    ui_step: int
