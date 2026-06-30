"""DeckTheme generation + one representative sample slide."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.services import agent_service, llm_adapter
from src.services import slide_service
from src.db.session import async_session_maker
from src.workflow.artifact_store import load_pinned, save_artifact
from src.workflow.schemas.artifacts import DeckOutline, DeckTheme, TaskBrief

THEME_SYSTEM = """你是 PPT 视觉主题设计师。根据大纲与简报输出 DeckTheme。纯 JSON：
{
  "colorTokens": {"primary":"#7c3aed","secondary":"#ede9fe","text":"#1e1b4b","background":"#f8fafc"},
  "typographyTokens": {"heading":"Microsoft YaHei","body":"PingFang SC","h1Size":"44px"},
  "spacingTokens": {"pagePadding":"48px","blockGap":"24px"},
  "radiusShadow": {"radius":"12px","shadow":"0 4px 24px rgba(0,0,0,0.08)"},
  "chartPalette": ["#7c3aed","#a78bfa","#c4b5fd"],
  "imageDirection": "专业商务插画，柔和光影",
  "layoutRules": ["标题左对齐","内容分栏"],
  "componentVariants": {"card":"elevated","header":"band"}
}"""


def _default_theme(brief: TaskBrief) -> DeckTheme:
    return DeckTheme(
        colorTokens={
            "primary": "#7c3aed",
            "secondary": "#ede9fe",
            "text": "#1e1b4b",
            "background": "#f8fafc",
        },
        typographyTokens={"heading": "Microsoft YaHei", "body": "PingFang SC"},
        spacingTokens={"pagePadding": "48px"},
        radiusShadow={"radius": "12px"},
        chartPalette=["#7c3aed", "#a78bfa", "#c4b5fd"],
        imageDirection=brief.visual_style,
        layoutRules=["顶栏色带标题", "卡片式内容区"],
        componentVariants={"card": "elevated"},
        version=0,
    )


async def generate_deck_theme(
    session: AsyncSession,
    task_id: str,
    brief: TaskBrief,
    outline: DeckOutline,
) -> DeckTheme:
    user = json.dumps(
        {"brief": brief.model_dump_public(), "outlineTitle": outline.deck_title},
        ensure_ascii=False,
    )
    theme = _default_theme(brief)
    try:
        raw = await agent_service._call_llm_json(
            user_content=user,
            system_prompt=THEME_SYSTEM,
            fallback_key="planning",
        )
        if raw:
            theme = DeckTheme.model_validate({**theme.model_dump(by_alias=True), **raw, "version": 0})
    except Exception:
        pass

    sample_slide = outline.slides[2] if len(outline.slides) > 2 else outline.slides[0]
    theme = theme.model_copy(
        update={
            "sampleSlideId": sample_slide.slide_id,
            "sampleSlideIndex": sample_slide.index,
            "version": 0,
        }
    )
    await save_artifact(session, task_id, "theme", theme, version=0, confirmed=False)
    return theme


async def generate_sample_slide(
    task_id: str,
    brief: TaskBrief,
    outline: DeckOutline,
    theme: DeckTheme,
) -> dict[str, Any]:
    """Generate exactly one representative HTML page using existing slide pipeline."""
    from sqlalchemy import select

    from src.db.models import Message

    user_brief = brief.topic or ""
    async with async_session_maker() as session:
        msg_stmt = (
            select(Message)
            .where(Message.task_id == task_id, Message.role == "user")
            .order_by(Message.created_at)
            .limit(1)
        )
        first_user_msg = (await session.scalars(msg_stmt)).first()
        if first_user_msg and first_user_msg.content.strip():
            user_brief = first_user_msg.content.strip()

    sample = next((s for s in outline.slides if s.slide_id == theme.sample_slide_id), outline.slides[0])
    page = {
        "id": sample.slide_id,
        "index": sample.index,
        "title": sample.title,
        "bullet_points": sample.key_points,
        "sort_order": sample.index,
    }
    task_context: dict[str, Any] = {
        "id": task_id,
        "title": brief.topic,
        "style": brief.visual_style,
        "audience": brief.audience,
        "scene_type": "general",
        "page_count": brief.slide_count_target,
        "user_brief": user_brief,
        "evidence_text": "",
        "outline_titles": "\n".join(f"  {s.index}. {s.title}" for s in outline.slides),
        "theme_tokens": theme.color_tokens,
    }
    total = len(outline.slides)
    html, verify_status, slide_id = await slide_service._generate_one_slide(
        task_id, page, task_context, total, update_workflow_stage=False
    )
    return {
        "slide_id": slide_id,
        "index": sample.index,
        "html_code": html,
        "verify_status": verify_status,
    }
