"""Confirmation API request/response models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from src.workflow.schemas.artifacts import DeckOutline, DeckTheme


class SubmitClarificationRequest(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    submit_mode: str | None = Field(default=None, alias="submitMode")

    model_config = {"populate_by_name": True}


class ConfirmActionResponse(BaseModel):
    ok: bool
    task_id: str = Field(alias="taskId")
    current_stage: str = Field(alias="currentStage")
    idempotent: bool = False
    message: str = ""

    model_config = {"populate_by_name": True}


class UpdateOutlineRequest(BaseModel):
    outline: DeckOutline


class UpdateThemeRequest(BaseModel):
    theme: DeckTheme


class BriefDataResponse(BaseModel):
    brief: dict[str, Any] | None = None
    clarification: dict[str, Any] | None = None
