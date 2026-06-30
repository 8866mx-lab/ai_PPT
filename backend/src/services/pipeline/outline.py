"""DeckOutline generation — wraps existing outline LLM; syncs OutlinePage rows."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import OutlinePage
from src.services import agent_service
from src.workflow.artifact_store import save_artifact
from src.workflow.schemas.artifacts import DeckOutline, DeckSection, DeckSlide, EvidenceItem, TaskBrief


def pages_to_deck_outline(
    pages: list[dict[str, Any]],
    brief: TaskBrief,
    evidence_ids: list[str] | None = None,
    *,
    version: int = 0,
) -> DeckOutline:
    slides: list[DeckSlide] = []
    section_slide_ids: list[str] = []
    for i, page in enumerate(pages, start=1):
        sid = str(uuid.uuid4())
        section_slide_ids.append(sid)
        bullets = list(page.get("bullet_points") or [])
        slides.append(
            DeckSlide(
                slideId=sid,
                index=i,
                title=str(page.get("title") or f"第 {i} 页"),
                purpose="封面" if i == 1 else ("目录" if i == 2 else "内容页"),
                keyPoints=bullets,
                evidenceIds=list(evidence_ids or [])[:2] if evidence_ids else [],
                visualSuggestion=brief.visual_style,
                layoutIntent="cover" if i == 1 else ("toc" if i == 2 else "content"),
            )
        )
    return DeckOutline(
        deckTitle=brief.topic,
        audience=brief.audience,
        objective=brief.purpose,
        narrative=brief.narrative_preference,
        sections=[
            DeckSection(sectionId=str(uuid.uuid4()), title="主体", slideIds=section_slide_ids)
        ],
        slides=slides,
        version=version,
    )


async def execute_outline_step(
    session: AsyncSession,
    task_id: str,
    user_message: str,
    brief: TaskBrief,
    evidence_items: list[EvidenceItem],
    *,
    plan_id: str,
    emit_events: bool = True,
) -> DeckOutline:
    """Generate deck outline; optionally emit Executor Timeline events."""
    from src.services import agent_service
    from src.workflow.agent_timeline import (
        emit_agent_narration,
        emit_agent_plan_step,
        emit_agent_presentation,
        step_id_for_index,
    )
    from src.workflow.stages import TaskStage

    if emit_events:
        await emit_agent_plan_step(
            task_id,
            plan_id=plan_id,
            step_id=step_id_for_index(3),
            step_index=3,
            status="running",
            stage=TaskStage.EVIDENCE_READY.value,
        )
        await agent_service._update_step_status(task_id, 3, "running")

    outline = await generate_deck_outline(session, task_id, user_message, brief, evidence_items)

    if emit_events:
        await emit_agent_narration(
            task_id,
            role="executor",
            text=f"已为您生成 {len(outline.slides)} 页演示大纲，请确认后继续。",
            stage=TaskStage.OUTLINE_GENERATED.value,
        )
        await emit_agent_presentation(
            task_id,
            action="outline_ready",
            detail="已生成演示大纲，请在中栏确认或编辑后继续。",
            stage=TaskStage.OUTLINE_GENERATED.value,
        )
        await emit_agent_plan_step(
            task_id,
            plan_id=plan_id,
            step_id=step_id_for_index(3),
            step_index=3,
            status="completed",
            stage=TaskStage.OUTLINE_GENERATED.value,
        )
        await agent_service._update_step_status(task_id, 3, "done")

    return outline


async def generate_deck_outline(
    session: AsyncSession,
    task_id: str,
    user_message: str,
    brief: TaskBrief,
    evidence_items: list[EvidenceItem],
) -> DeckOutline:
    understanding = {
        "scene_type": "general",
        "audience": brief.audience,
        "page_count": brief.slide_count_target,
        "style": brief.visual_style,
        "title": brief.topic,
    }
    summary_points = [{"text": e.summary, "source": e.title, "confidence": e.confidence} for e in evidence_items if e.summary]
    search_results = [
        {"title": e.title, "snippet": e.summary, "url": e.source_url or ""}
        for e in evidence_items
        if e.type == "web_search"
    ]
    pages = await agent_service._stage_outline(
        user_message, understanding, summary_points, search_results or None
    )
    ev_ids = [e.evidence_id for e in evidence_items]
    outline = pages_to_deck_outline(pages, brief, ev_ids, version=0)
    await save_artifact(session, task_id, "outline", outline, version=0, confirmed=False)
    await sync_outline_pages(session, task_id, outline)
    await agent_service._save_outline(task_id, pages)
    return outline


async def sync_outline_pages(session: AsyncSession, task_id: str, outline: DeckOutline) -> None:
    await session.execute(delete(OutlinePage).where(OutlinePage.task_id == task_id))
    for slide in outline.slides:
        session.add(
            OutlinePage(
                id=slide.slide_id,
                task_id=task_id,
                index=slide.index,
                title=slide.title,
                bullet_points=slide.key_points,
                sort_order=slide.index,
            )
        )
    await session.commit()


def deck_outline_from_pages(pages: list[dict[str, Any]], brief: TaskBrief) -> DeckOutline:
    return pages_to_deck_outline(pages, brief, version=0)
