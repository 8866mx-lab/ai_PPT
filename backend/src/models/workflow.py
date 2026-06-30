"""Workflow API response models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from src.workflow.snapshot import TaskSnapshot


class AgentEventItem(BaseModel):
    event_id: str = Field(alias="eventId")
    task_id: str = Field(alias="taskId")
    run_id: str | None = Field(default=None, alias="runId")
    sequence: int
    stage: str
    type: str
    label: str = ""
    progress: float | None = None
    public_payload: dict[str, Any] = Field(default_factory=dict, alias="publicPayload")
    created_at: str = Field(alias="createdAt")

    model_config = {"populate_by_name": True}


class TaskEventsListResponse(BaseModel):
    items: list[AgentEventItem]
    last_sequence: int = Field(alias="lastSequence")

    model_config = {"populate_by_name": True}


class TaskSnapshotResponse(BaseModel):
    snapshot: TaskSnapshot


class TaskControlResponse(BaseModel):
    ok: bool
    task_id: str = Field(alias="taskId")
    current_stage: str = Field(alias="currentStage")

    model_config = {"populate_by_name": True}
