"""Requirement parsing — wraps existing understanding LLM."""

from __future__ import annotations

from typing import Any

from src.services import agent_service
from src.workflow.artifact_store import save_artifact_by_task_id
from src.workflow.brief_defaults import apply_brief_defaults
from src.workflow.schemas.artifacts import TaskBrief


async def parse_task_brief(task_id: str, user_message: str) -> TaskBrief:
    raw = await agent_service._stage_understanding(user_message)
    brief = apply_brief_defaults(raw, user_message=user_message)
    brief = brief.model_copy(update={"version": 0})
    await save_artifact_by_task_id(task_id, "brief", brief, version=0, confirmed=False)
    await agent_service._patch_task_meta(
        task_id,
        title=brief.topic,
        scene_type=str(raw.get("scene_type", "general")),
        audience=brief.audience,
        style=brief.visual_style,
        page_count=brief.slide_count_target,
    )
    return brief


async def persist_confirmed_brief(task_id: str, brief: TaskBrief, version: int) -> None:
    confirmed = brief.model_copy(update={"version": version})
    await save_artifact_by_task_id(task_id, "brief", confirmed, version=version, confirmed=True)
