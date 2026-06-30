"""Slide generation service (B05, B06, B09).

Pipeline per slide page:
  OutlinePage → Slide Planner (LLM → SlidePlan)
              → Image Matching (image_adapter)
              → HTML Generation (LLM → 16:9 HTML)
              → Verifier (rule-based, max 2 retries)
              → Save to DB, broadcast SSE slide_ready

Slide generation is launched as a background coroutine from
POST /outline/confirm (T-011) via start_slide_generation().

Regeneration of a single page is POST /slides/{index}/regenerate (T-013).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
import uuid
from typing import Any

from pycore.core.logger import get_logger
from src.db.session import async_session_maker
from src.services import image_adapter, llm_adapter
from src.services.llm_adapter import LLMCallError
from src.services import prompts as ppt_prompts
from src.utils.status_mapping import status_to_ui_step
from src.workflow.service import transition_task_by_id
from src.workflow.stages import TaskStage

logger = get_logger()

_MAX_VERIFY_RETRIES = 2
_MAX_PAGE_COUNT = 10  # PRD BR-06


# ---------------------------------------------------------------------------
# Slide Planner (LLM)
# ---------------------------------------------------------------------------

_SLIDE_PLAN_FALLBACK: dict[str, Any] = {
    "layout_type": "content",
    "content_blocks": [
        {"type": "title", "text": "【占位标题】"},
        {"type": "body", "text": "【LLM Key 未配置，此页为降级占位内容】"},
    ],
    "visual_hints": [],
}


def _default_visual_hint(page: dict[str, Any], task_context: dict[str, Any]) -> str:
    title = page.get("title", "主题")
    style = task_context.get("style", "专业商务")
    return f"与「{title}」相关的{style}风格场景插画，现代简洁，柔和光影"


def _ensure_visual_hints(
    slide_plan: dict[str, Any],
    page: dict[str, Any],
    task_context: dict[str, Any],
) -> list[str]:
    hints: list[str] = list(slide_plan.get("visual_hints") or [])
    layout = str(slide_plan.get("layout_type", "content"))
    if layout == "toc":
        return hints
    if not hints:
        hints = [_default_visual_hint(page, task_context)]
    slide_plan["visual_hints"] = hints
    return hints


async def _slide_planner(
    page: dict[str, Any],
    task_context: dict[str, Any],
    extra_instruction: str = "",
) -> dict[str, Any]:
    """Use LLM to produce a SlidePlan from an outline page."""
    prompt = ppt_prompts.slide_planner_user(page, task_context, extra_instruction)
    retry_suffix = ""

    for attempt in range(3):
        raw = await llm_adapter.chat_completion(
            [{"role": "user", "content": prompt + retry_suffix}],
            system_prompt=ppt_prompts.SLIDE_PLANNER_SYSTEM,
            fallback_key=None,
        )
        parsed = _try_parse_json(raw)
        if parsed and "layout_type" in parsed:
            _ensure_visual_hints(parsed, page, task_context)
            return parsed
        retry_suffix = (
            "\n\n上次输出不是合法 JSON 或缺少 layout_type。"
            "请只输出纯 JSON 对象，禁止 markdown 代码块。"
        )
        logger.warning("Slide planner JSON parse failed", attempt=attempt + 1)

    if llm_adapter.is_using_fallback():
        fallback = dict(_SLIDE_PLAN_FALLBACK)
        fallback["visual_hints"] = [_default_visual_hint(page, task_context)]
        return fallback
    raise LLMCallError("Slide Planner 未能从 Kimi 获得有效 JSON")


# ---------------------------------------------------------------------------
# HTML Generator (LLM)
# ---------------------------------------------------------------------------

def _wrap_slide_document(section_html: str) -> str:
    """Wrap slide section in a full HTML document with iframe auto-scaling."""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  html, body {{ width:100%; height:100%; overflow:hidden; background:#e5e7eb; }}
  #viewport {{
    width:100%; height:100%;
    display:flex; align-items:center; justify-content:center;
  }}
  #scale-wrap {{
    width:1280px; height:720px;
    transform-origin:center center;
  }}
</style>
</head>
<body>
<div id="viewport"><div id="scale-wrap">{section_html}</div></div>
<script>
(function() {{
  function fit() {{
    var wrap = document.getElementById('scale-wrap');
    if (!wrap) return;
    var s = Math.min(window.innerWidth / 1280, window.innerHeight / 720);
    wrap.style.transform = 'scale(' + s + ')';
  }}
  window.addEventListener('resize', fit);
  fit();
}})();
</script>
</body>
</html>"""


def _inject_image_into_html(html: str, image_uri: str) -> str:
    if not image_uri or image_uri.startswith("data:image/png;base64,iVBORw0KGgo"):
        return html
    if "IMAGE_DATA_URI" in html:
        return html.replace("IMAGE_DATA_URI", image_uri)
    if "{IMAGE_SRC}" in html:
        return html.replace("{IMAGE_SRC}", image_uri)
    # Append image block if LLM omitted it
    insert = (
        f'<div style="margin-top:16px;"><img src="{image_uri}" alt="配图" '
        'style="width:100%;max-height:280px;object-fit:cover;border-radius:12px;'
        'box-shadow:0 4px 16px rgba(0,0,0,.12);"/></div>'
    )
    closing = "</section>"
    if closing in html:
        return html.replace(closing, insert + closing, 1)
    return html + insert


def _rich_fallback_html(
    page: dict[str, Any],
    slide_plan: dict[str, Any],
    images: list[str],
) -> str:
    title = page.get("title", "")
    bullets = page.get("bullet_points", [])
    layout = slide_plan.get("layout_type", "content")
    bullet_html = "".join(
        f'<li style="margin:12px 0;font-size:22px;color:#1f2937;">{b}</li>' for b in bullets
    )
    img = images[0] if images else ""
    img_block = (
        f'<img src="{img}" style="width:100%;height:100%;object-fit:cover;border-radius:16px;" alt=""/>'
        if img
        else '<div style="width:100%;height:100%;background:linear-gradient(135deg,#7c3aed22,#ede9fe);border-radius:16px;"></div>'
    )
    if layout == "cover":
        return (
            '<section class="slide" style="width:1280px;height:720px;overflow:hidden;box-sizing:border-box;'
            'background:linear-gradient(135deg,#4c1d95 0%,#7c3aed 50%,#a78bfa 100%);'
            'display:flex;flex-direction:column;justify-content:center;padding:80px;color:#fff;'
            'font-family:\'Microsoft YaHei\',sans-serif;position:relative;">'
            '<div style="position:absolute;right:-80px;top:-80px;width:400px;height:400px;'
            'border-radius:50%;background:rgba(255,255,255,.08);"></div>'
            f'<h1 style="font-size:52px;font-weight:700;margin-bottom:20px;line-height:1.2;">{title}</h1>'
            '<p style="font-size:26px;opacity:.9;">专业演示文稿</p></section>'
        )
    return (
        '<section class="slide" style="width:1280px;height:720px;overflow:hidden;box-sizing:border-box;'
        'background:#f8fafc;font-family:\'Microsoft YaHei\',sans-serif;display:flex;flex-direction:column;">'
        '<div style="background:linear-gradient(90deg,#7c3aed,#9333ea);padding:28px 48px;">'
        f'<h1 style="font-size:38px;color:#fff;margin:0;">{title}</h1></div>'
        '<div style="flex:1;display:flex;padding:40px 48px;gap:32px;">'
        f'<ul style="flex:1;list-style:none;padding:0;">{bullet_html}</ul>'
        f'<div style="flex:0 0 380px;">{img_block}</div>'
        "</div></section>"
    )


async def _generate_html(
    slide_plan: dict[str, Any],
    assets: dict[str, Any],
    page: dict[str, Any],
    task_context: dict[str, Any],
    *,
    verify_issues: list[str] | None = None,
) -> str:
    """Use LLM to generate 16:9 HTML for a slide from its SlidePlan."""
    images: list[str] = list(assets.get("images", []))
    has_real_image = bool(
        images and not images[0].startswith("data:image/png;base64,iVBORw0KGgo")
    )

    base_prompt = ppt_prompts.html_generator_user(
        slide_plan, page, task_context, has_image=has_real_image
    )
    if has_real_image:
        base_prompt += (
            "\n【配图】必须在布局中嵌入图片，img 的 src 属性写为字面量 IMAGE_DATA_URI（不要改写成其他值）。"
        )

    retry_suffix = ""
    if verify_issues:
        retry_suffix = (
            "\n\n【上次校验未通过】"
            + "；".join(verify_issues)
            + "。请修正后重新输出完整 <section class=\"slide\">...</section>。"
        )

    for attempt in range(3):
        raw = await llm_adapter.chat_completion(
            [{"role": "user", "content": base_prompt + retry_suffix}],
            system_prompt=ppt_prompts.HTML_GENERATOR_SYSTEM,
            fallback_key=None,
            max_tokens=4096,  # 从 8192 降至 4096，预计可提速 40-50%
            temperature=0.6,
        )

        html = _extract_html_section(raw)
        if html:
            if has_real_image:
                html = _inject_image_into_html(html, images[0])
            return _wrap_slide_document(html)

        retry_suffix = (
            "\n\n上次输出未包含完整的 <section class=\"slide\">...</section>。"
            "请严格只输出一个 section 根元素，全部 CSS 内联，禁止 markdown。"
        )
        logger.warning("HTML section extraction failed", attempt=attempt + 1)

    if llm_adapter.is_using_fallback():
        html = _rich_fallback_html(page, slide_plan, images)
        return _wrap_slide_document(html)
    raise LLMCallError("HTML 生成未能从 Kimi 获得有效 section 片段")


def _extract_html_section(text: str) -> str:
    """Extract the <section ...>...</section> HTML fragment from LLM output."""
    text = text.strip()
    # Strip markdown fences
    if "```" in text:
        lines = text.splitlines()
        text = "\n".join(
            line for line in lines if not line.strip().startswith("```")
        ).strip()

    lower = text.lower()
    start = lower.find("<section")
    end = lower.rfind("</section>")
    if start != -1 and end != -1:
        return text[start : end + len("</section>")]
    return ""


# ---------------------------------------------------------------------------
# Verifier (rule-based) — implementation in services/verifier/slide_verifier.py
# ---------------------------------------------------------------------------


def _verify_slide(
    html_code: str,
    slide_plan: dict[str, Any],
    page: dict[str, Any],
) -> tuple[bool, list[str]]:
    """Rule-based HTML verifier. Returns (ok, issues)."""
    from src.services.verifier.slide_verifier import verify_slide

    index = int(page.get("index", 0) or 0)
    result = verify_slide(html_code, slide_plan, page, slide_index=index or None)
    return result.passed, list(result.issues)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------


async def _upsert_slide(
    task_id: str,
    index: int,
    title: str,
    html_code: str,
    slide_plan: dict[str, Any],
    assets: dict[str, Any],
    verify_status: str,
) -> str:
    """Insert or update a Slide row; returns the slide id."""
    from sqlalchemy import select, update

    from src.db.models import Slide

    async with async_session_maker() as session:
        stmt = select(Slide).where(Slide.task_id == task_id, Slide.index == index)
        existing = (await session.scalars(stmt)).first()
        if existing is not None:
            await session.execute(
                update(Slide)
                .where(Slide.task_id == task_id, Slide.index == index)
                .values(
                    title=title,
                    html_code=html_code,
                    slide_plan=slide_plan,
                    assets=assets,
                    verify_status=verify_status,
                )
            )
            await session.commit()
            return existing.id
        else:
            slide_id = str(uuid.uuid4())
            session.add(
                Slide(
                    id=slide_id,
                    task_id=task_id,
                    index=index,
                    title=title,
                    html_code=html_code,
                    slide_plan=slide_plan,
                    assets=assets,
                    verify_status=verify_status,
                )
            )
            await session.commit()
            return slide_id


async def _update_task_status(task_id: str, stage: TaskStage, message: str, **kwargs: Any) -> None:
    """Transition task stage via workflow service (no direct status writes)."""
    patch = kwargs.pop("stage_progress_patch", None)
    stage_progress = {"message": message}
    if isinstance(patch, dict):
        stage_progress.update(patch)
    result = await transition_task_by_id(
        task_id,
        stage,
        progress=kwargs.pop("progress", None),
        stage_progress_patch=stage_progress,
        bump_deck_version=kwargs.pop("bump_deck_version", False),
        last_error=kwargs.pop("last_error", None),
        record_artifact=kwargs.pop("record_artifact", None),
        **kwargs,
    )
    if not result.ok:
        assert result.error is not None
        raise RuntimeError(result.error.message)
    snap = result.snapshot
    assert snap is not None
    await _broadcast(
        task_id,
        "status",
        {
            "status": snap.status,
            "current_stage": snap.current_stage,
            "ui_step": snap.ui_step,
            "message": message,
        },
    )


async def _emit_status(task_id: str, stage: TaskStage, message: str, **kwargs: Any) -> None:
    await _update_task_status(task_id, stage, message, **kwargs)


async def _save_assistant_message_slide(task_id: str, content: str) -> None:
    from src.db.models import Message

    async with async_session_maker() as session:
        msg = Message(task_id=task_id, role="assistant", content=content)
        session.add(msg)
        await session.commit()


# ---------------------------------------------------------------------------
# SSE broadcast (re-uses agent_service pub/sub)
# ---------------------------------------------------------------------------


async def _broadcast(task_id: str, event_type: str, data: dict[str, Any]) -> None:
    from src.services.agent_service import _broadcast as agent_broadcast

    await agent_broadcast(task_id, event_type, data)


# ---------------------------------------------------------------------------
# Per-page pipeline
# ---------------------------------------------------------------------------


async def _generate_one_slide(
    task_id: str,
    page: dict[str, Any],
    task_context: dict[str, Any],
    total_pages: int,
    extra_instruction: str = "",
    *,
    update_workflow_stage: bool = True,
) -> tuple[str, str, str]:
    """Run the full pipeline for a single outline page.

    Returns (html_code, verify_status, slide_id).

    When ``update_workflow_stage`` is False (theme sample preview), skip task stage
    transitions so theme-confirm guards are not tripped before the user confirms design.
    """
    index: int = page.get("index", 1)

    async def _maybe_emit_status(stage: TaskStage, message: str, **kwargs: Any) -> None:
        if update_workflow_stage:
            await _emit_status(task_id, stage, message, **kwargs)

    # 1. Slide Planner
    await _broadcast(
        task_id,
        "slide_progress",
        {"index": index, "total": total_pages, "phase": "slide_planning"},
    )
    await _maybe_emit_status(
        TaskStage.CONTENT_GENERATING,
        f"正在规划第 {index} 页内容",
    )
    slide_plan = await _slide_planner(page, task_context, extra_instruction)

    # 2. Image generation (always try for non-toc pages)
    visual_hints = _ensure_visual_hints(slide_plan, page, task_context)
    images: list[str] = []
    layout = str(slide_plan.get("layout_type", "content"))
    if layout != "toc" and visual_hints:
        await _broadcast(
            task_id,
            "slide_progress",
            {"index": index, "total": total_pages, "phase": "asset_matching"},
        )
        await _maybe_emit_status(
            TaskStage.ASSET_GENERATING,
            f"正在生成第 {index} 页配图",
        )
        hint = ppt_prompts.image_prompt(visual_hints[0], page, task_context)
        img_uri = await image_adapter.generate_image(hint)
        images.append(img_uri)
    assets: dict[str, Any] = {"images": images, "chart_config": None, "matched_files": []}

    # 3. HTML generation (with retries via Verifier)
    await _broadcast(
        task_id,
        "slide_progress",
        {"index": index, "total": total_pages, "phase": "generating_html"},
    )
    await _maybe_emit_status(
        TaskStage.HTML_RENDERING,
        f"正在生成第 {index} 页 HTML",
    )

    html_code = ""
    verify_status = "fail"
    verify_issues: list[str] = []
    for attempt in range(_MAX_VERIFY_RETRIES + 1):
        html_code = await _generate_html(
            slide_plan,
            assets,
            page,
            task_context,
            verify_issues=verify_issues if attempt > 0 else None,
        )

        await _broadcast(
            task_id,
            "slide_progress",
            {"index": index, "total": total_pages, "phase": "verifying"},
        )
        await _maybe_emit_status(
            TaskStage.VERIFYING,
            f"正在校验第 {index} 页",
        )
        ok, issues = _verify_slide(html_code, slide_plan, page)
        if ok:
            verify_status = "pass"
            break
        verify_issues = issues
        logger.warning(
            "Slide verify failed",
            task_id=task_id,
            index=index,
            attempt=attempt,
            issues=issues,
        )
        if attempt < _MAX_VERIFY_RETRIES:
            await _broadcast(
                task_id,
                "error",
                {"code": 500, "message": f"第 {index} 页验证失败，正在重试（第 {attempt + 1} 次）"},
            )
            await asyncio.sleep(0.5)
        else:
            verify_status = "fail"
            logger.error("Slide verify failed after max retries", task_id=task_id, index=index)
            from src.workflow.agent_timeline import emit_agent_verify_issue

            issue_text = f"第 {index} 页校验未通过：{'; '.join(issues[:3]) if issues else '内容异常'}"
            # Use PREVIEW_READY stage so the card appears after outline confirmation
            await emit_agent_verify_issue(
                task_id,
                text=issue_text,
                stage=TaskStage.PREVIEW_READY.value,
                slide_index=index,
            )

    # 4. Save to DB
    title: str = page.get("title", "")
    slide_id = await _upsert_slide(
        task_id, index, title, html_code, slide_plan, assets, verify_status
    )
    if update_workflow_stage:
        await _update_task_status(
            task_id,
            TaskStage.VERIFYING,
            f"第 {index} 页已保存",
            record_artifact=(
                "html",
                str(index),
                {"slide_id": slide_id, "verify_status": verify_status},
            ),
        )

    # 5. Broadcast slide_ready
    await _broadcast(
        task_id,
        "slide_ready",
        {
            "index": index,
            "verify_status": verify_status,
            "preview_url": f"/api/tasks/{task_id}/slides/{index}",
        },
    )

    from src.workflow.checkpoints import create_checkpoint_by_task_id

    if update_workflow_stage:
        await create_checkpoint_by_task_id(
            task_id,
            stage=f"HTML_RENDERING:{index}",
            artifact_refs={"slide_id": slide_id, "index": index},
        )

    return html_code, verify_status, slide_id


# ---------------------------------------------------------------------------
# Main generation loop (called from POST /outline/confirm)
# ---------------------------------------------------------------------------

_running_generations: set[str] = set()


async def generate_slides_for_task(task_id: str) -> None:
    """Background coroutine: generate all slides for *task_id*.

    DEPRECATED — not used on the production path. Slide generation is triggered via
    ``start_slide_generation`` → ``workflow_service`` slides 图段 →
    ``generate_slides_for_orchestrator``. Kept for reference/tests only.
    """
    if task_id in _running_generations:
        logger.warning("Slide generation already running", task_id=task_id)
        return

    _running_generations.add(task_id)
    try:
        await _generate_slides_inner(task_id)
    except Exception as exc:
        logger.error("Slide generation crashed", task_id=task_id, error_msg=str(exc))
        with contextlib.suppress(Exception):
            await _broadcast(
                task_id,
                "error",
                {"code": 500, "message": f"幻灯片生成异常: {exc}"},
            )
        with contextlib.suppress(Exception):
            await _update_task_status(
                task_id,
                TaskStage.FAILED_RETRYABLE,
                f"幻灯片生成异常: {exc}",
                last_error={"code": 500, "message": str(exc)},
            )
    finally:
        _running_generations.discard(task_id)


async def _get_outline_pages(task_id: str) -> list[dict[str, Any]]:
    from sqlalchemy import select

    from src.db.models import OutlinePage

    async with async_session_maker() as session:
        stmt = (
            select(OutlinePage)
            .where(OutlinePage.task_id == task_id)
            .order_by(OutlinePage.sort_order, OutlinePage.index)
        )
        rows = (await session.scalars(stmt)).all()
        return [
            {
                "id": r.id,
                "index": r.index,
                "title": r.title,
                "bullet_points": list(r.bullet_points) if r.bullet_points else [],
                "sort_order": r.sort_order,
            }
            for r in rows
        ]


async def _get_task_context(task_id: str) -> dict[str, Any]:
    from sqlalchemy import select

    from src.db.models import EvidenceSource, Message, OutlinePage, Task
    from src.workflow.artifact_store import load_pinned
    from src.workflow.schemas.artifacts import DeckOutline, DeckTheme, TaskBrief

    async with async_session_maker() as session:
        task = await session.get(Task, task_id)
        if task is None:
            return {}

        pinned_outline = await load_pinned(session, task_id, "outline", DeckOutline)
        pinned_theme = await load_pinned(session, task_id, "theme", DeckTheme)
        pinned_brief = await load_pinned(session, task_id, "brief", TaskBrief)

        msg_stmt = (
            select(Message)
            .where(Message.task_id == task_id, Message.role == "user")
            .order_by(Message.created_at)
            .limit(1)
        )
        first_user_msg = (await session.scalars(msg_stmt)).first()
        user_brief = first_user_msg.content if first_user_msg else ""

        ev_stmt = select(EvidenceSource).where(EvidenceSource.task_id == task_id)
        evidence_rows = (await session.scalars(ev_stmt)).all()
        evidence_parts: list[str] = []
        for row in evidence_rows:
            if row.title == "联网检索已跳过":
                continue
            if row.summary.strip():
                label = row.title or row.type
                evidence_parts.append(f"- {label}: {row.summary.strip()}")
        evidence_text = (
            "【证据与检索材料】\n" + "\n".join(evidence_parts)
            if evidence_parts
            else ""
        )

        outline_stmt = (
            select(OutlinePage)
            .where(OutlinePage.task_id == task_id)
            .order_by(OutlinePage.sort_order, OutlinePage.index)
        )
        outline_rows = (await session.scalars(outline_stmt)).all()
        outline_titles = "\n".join(
            f"  {r.index}. {r.title}" for r in outline_rows
        )

        return {
            "id": task.id,
            "title": pinned_brief.topic if pinned_brief else task.title,
            "scene_type": task.scene_type,
            "audience": pinned_brief.audience if pinned_brief else task.audience,
            "style": pinned_brief.visual_style if pinned_brief else task.style,
            "page_count": pinned_brief.slide_count_target if pinned_brief else task.page_count,
            "user_brief": user_brief,
            "evidence_text": evidence_text,
            "outline_titles": outline_titles,
            "pinned_outline_version": int(task.outline_version or 0),
            "pinned_theme_version": int(task.theme_version or 0),
            "theme_tokens": pinned_theme.color_tokens if pinned_theme else {},
            "deck_outline": pinned_outline.model_dump(by_alias=True) if pinned_outline else None,
        }


async def _get_completed_slide_indices(task_id: str) -> set[int]:
    from sqlalchemy import select

    from src.db.models import Slide

    async with async_session_maker() as session:
        stmt = select(Slide.index).where(Slide.task_id == task_id)
        rows = (await session.scalars(stmt)).all()
        return set(rows)


async def _generate_slides_inner(task_id: str) -> dict[str, Any]:
    logger.info("Starting batch slide generation", task_id=task_id)
    await _emit_status(task_id, TaskStage.SLIDE_PLANNING, "正在规划幻灯片页面结构")

    pages = await _get_outline_pages(task_id)
    task_context = await _get_task_context(task_id)

    # Limit to PRD BR-06 max page count
    pages = pages[:_MAX_PAGE_COUNT]
    total = len(pages)

    logger.info("Batch generation initialized", task_id=task_id, total_pages=total)

    if total == 0:
        logger.warning("No outline pages found for slide generation", task_id=task_id)
        await _update_task_status(task_id, TaskStage.PREVIEW_READY, "生成完成")
        return {"total": 0, "summary": "无大纲页面"}

    completed = await _get_completed_slide_indices(task_id)
    failed_indices: list[int] = []
    generated_this_run = 0

    fallback_note = (
        "\n> ⚠️ LLM Key 未配置，幻灯片内容为降级占位，请在「系统设置」配置 API Key 后重新生成。"
        if llm_adapter.is_using_fallback()
        else ""
    )
    image_note = (
        "\n> ⚠️ 配图 Key 未配置，幻灯片将使用占位图。"
        if not image_adapter.is_image_available()
        else ""
    )

    for page in pages:
        idx = int(page["index"])
        if idx in completed:
            logger.info("Skipping already generated slide", task_id=task_id, index=idx)
            continue
        try:
            logger.info("Starting slide generation", task_id=task_id, index=idx, total=total)
            # 批量生成时不更新全局任务状态，避免状态转换冲突（VERIFYING → CONTENT_GENERATING 不允许）
            await _generate_one_slide(task_id, page, task_context, total, update_workflow_stage=False)
            generated_this_run += 1
            logger.info("Slide generation completed", task_id=task_id, index=idx, generated_count=generated_this_run)
        except Exception as exc:
            failed_indices.append(idx)
            logger.error("Single slide generation failed", task_id=task_id, index=idx, error=str(exc), exc_info=True)
            with contextlib.suppress(Exception):
                await _broadcast(
                    task_id,
                    "error",
                    {"code": 500, "message": f"第 {idx} 页生成失败，继续生成后续页面"},
                )
            # Continue generating remaining slides even if one fails
        await asyncio.sleep(0.2)
    
    logger.info(
        "Batch slide generation finished",
        task_id=task_id,
        generated_this_run=generated_this_run,
        total_completed=len(completed) + generated_this_run,
        total_expected=total,
        failed=failed_indices,
    )

    success_count = len(completed) + generated_this_run
    logger.info(
        "Generation summary",
        task_id=task_id,
        previously_completed=len(completed),
        generated_this_run=generated_this_run,
        success_count=success_count,
        total_expected=total,
        failed_indices=failed_indices,
    )
    
    if success_count == 0 and failed_indices:
        await _update_task_status(
            task_id,
            TaskStage.FAILED_RETRYABLE,
            "所有页面生成失败",
            last_error={"code": 500, "message": f"失败页面: {failed_indices}"},
        )
        return {"total": 0, "summary": "生成失败", "failed": failed_indices}

    if failed_indices:
        await _emit_status(
            task_id,
            TaskStage.PREVIEW_READY,
            f"已完成 {success_count}/{total} 页，{len(failed_indices)} 页失败",
            progress=success_count / total if total > 0 else 1.0,
            stage_progress_patch={"failed_slides": failed_indices},
        )
        completion_msg = (
            f"批量生成完成：成功 {success_count} 页，失败 {len(failed_indices)} 页（页码：{', '.join(map(str, failed_indices[:5]))}{'...' if len(failed_indices) > 5 else ''}）。"
            f"您可以在右侧查看预览，失败的页面可单独重试。"
            f"{fallback_note}{image_note}"
        )
    else:
        await _emit_status(task_id, TaskStage.PREVIEW_READY, "所有幻灯片生成完成", progress=1.0)
        completion_msg = (
            f"已成功生成 {total} 页幻灯片！您可以在右侧查看预览和 HTML 代码。"
            f"{fallback_note}{image_note}"
        )
    
    from src.workflow.checkpoints import create_checkpoint_by_task_id

    await create_checkpoint_by_task_id(task_id, stage=TaskStage.PREVIEW_READY, artifact_refs={"total": total})
    # 生成完成后停在 PREVIEW_READY，不自动转到 DONE（用户查看预览后可手动导出或编辑）
    await _save_assistant_message_slide(task_id, completion_msg)

    logger.info(
        "Slide generation completed successfully",
        task_id=task_id,
        total=total,
        success=success_count,
        failed=len(failed_indices),
    )
    return {
        "total": total,
        "success": success_count,
        "failed": failed_indices,
        "summary": f"成功生成 {success_count}/{total} 页幻灯片",
    }


async def generate_slides_for_orchestrator(
    task_id: str,
    *,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Orchestrator entry — resume-safe slide batch generation."""
    return await _generate_slides_inner(task_id)


async def regenerate_slide_for_orchestrator(
    task_id: str,
    index: int,
    instruction: str,
    *,
    run_id: str | None = None,
) -> None:
    await _regen_inner(task_id, index, instruction)


def start_slide_generation(task_id: str) -> None:
    """Schedule slide generation via workflow orchestrator."""
    from src.workflow.orchestrator import schedule_advance

    schedule_advance(task_id)


# ---------------------------------------------------------------------------
# Regeneration pipeline (T-013)
# ---------------------------------------------------------------------------

_running_regen: set[str] = set()


async def regenerate_single_slide(
    task_id: str, index: int, instruction: str
) -> None:
    """Background coroutine: re-generate slide at *index* for *task_id*."""
    key = f"{task_id}:{index}"
    if key in _running_regen:
        logger.warning("Regen already running", task_id=task_id, index=index)
        return

    _running_regen.add(key)
    try:
        await _regen_inner(task_id, index, instruction)
    except Exception as exc:
        logger.error("Regen crashed", task_id=task_id, index=index, error_msg=str(exc))
        with contextlib.suppress(Exception):
            await _broadcast(
                task_id,
                "error",
                {"code": 500, "message": f"第 {index} 页重生成异常: {exc}"},
            )
    finally:
        _running_regen.discard(key)
        with contextlib.suppress(Exception):
            await _update_task_status(task_id, TaskStage.PREVIEW_READY, "重生成结束")


async def _regen_inner(task_id: str, index: int, instruction: str) -> None:
    await _emit_status(task_id, TaskStage.EDITING, f"正在重新生成第 {index} 页")

    pages = await _get_outline_pages(task_id)
    task_context = await _get_task_context(task_id)

    # Find the target page
    target_page = next((p for p in pages if p["index"] == index), None)
    if target_page is None:
        # Fallback: create a minimal page descriptor
        target_page = {"index": index, "title": f"第 {index} 页", "bullet_points": [], "sort_order": index}

    total = len(pages) or 1
    await _generate_one_slide(task_id, target_page, task_context, total, instruction)

    # Update task status back to completed
    await _emit_status(task_id, TaskStage.PREVIEW_READY, f"第 {index} 页已重新生成")

    # Save an assistant message
    await _save_assistant_message_slide(task_id, f"第 {index} 页已更新，请在右侧查看新的预览。")


def start_slide_regeneration(task_id: str, index: int, instruction: str) -> None:
    """Schedule single-slide regeneration via orchestrator."""
    from src.workflow.orchestrator import schedule_advance

    schedule_advance(task_id, slide_index=index, instruction=instruction)


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------


def _try_parse_json(text: str) -> dict[str, Any]:
    """Parse JSON from LLM output (may contain markdown fences)."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(
            line for line in lines if not line.strip().startswith("```")
        ).strip()
    try:
        result = json.loads(text)
        if isinstance(result, dict):
            return result
        return {}
    except (json.JSONDecodeError, ValueError):
        return {}
