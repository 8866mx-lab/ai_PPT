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
import uuid
from typing import Any

from pycore.core.logger import get_logger
from src.db.session import async_session_maker
from src.services import image_adapter, llm_adapter
from src.services.llm_adapter import LLMCallError
from src.services import prompts as ppt_prompts
from src.utils.status_mapping import status_to_ui_step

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
            max_tokens=8192,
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
# Verifier (rule-based)
# ---------------------------------------------------------------------------


def _count_cjk(text: str) -> int:
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")


def _verify_slide(
    html_code: str,
    slide_plan: dict[str, Any],
    page: dict[str, Any],
) -> tuple[bool, list[str]]:
    """Rule-based HTML verifier. Returns (ok, issues)."""
    issues: list[str] = []
    if not html_code.strip():
        issues.append("HTML 为空")
        return False, issues
    if "<section" not in html_code.lower():
        issues.append("缺少 <section> 根元素")
    has_title = any(tag in html_code.lower() for tag in ["<h1", "<h2", "<h3", "<title"])
    if not has_title:
        issues.append("未找到标题元素 (h1/h2/h3)")

    layout = str(slide_plan.get("layout_type", "content"))
    min_chars = 30 if layout in {"cover", "toc"} else 80
    if _count_cjk(html_code) < min_chars:
        issues.append(f"页面汉字过少（<{min_chars}），内容不充实")

    for bullet in page.get("bullet_points", []):
        snippet = str(bullet)[:12]
        if snippet and snippet not in html_code:
            issues.append(f"大纲要点未呈现: {snippet}…")

    if issues:
        return False, issues
    return True, []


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


async def _update_task_status(task_id: str, status: str) -> None:
    from sqlalchemy import update

    from src.db.models import Task

    async with async_session_maker() as session:
        await session.execute(
            update(Task).where(Task.id == task_id).values(status=status)
        )
        await session.commit()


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


async def _emit_status(task_id: str, status: str, message: str) -> None:

    ui_step = status_to_ui_step(status)
    await _update_task_status(task_id, status)
    await _broadcast(
        task_id,
        "status",
        {"status": status, "ui_step": ui_step, "message": message},
    )


# ---------------------------------------------------------------------------
# Per-page pipeline
# ---------------------------------------------------------------------------


async def _generate_one_slide(
    task_id: str,
    page: dict[str, Any],
    task_context: dict[str, Any],
    total_pages: int,
    extra_instruction: str = "",
) -> tuple[str, str, str]:
    """Run the full pipeline for a single outline page.

    Returns (html_code, verify_status, slide_id).
    """
    index: int = page.get("index", 1)

    # Broadcast progress
    await _broadcast(
        task_id,
        "slide_progress",
        {"index": index, "total": total_pages, "phase": "slide_planning"},
    )

    # 1. Slide Planner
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

    # 4. Save to DB
    title: str = page.get("title", "")
    slide_id = await _upsert_slide(
        task_id, index, title, html_code, slide_plan, assets, verify_status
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

    return html_code, verify_status, slide_id


# ---------------------------------------------------------------------------
# Main generation loop (called from POST /outline/confirm)
# ---------------------------------------------------------------------------

_running_generations: set[str] = set()


async def generate_slides_for_task(task_id: str) -> None:
    """Background coroutine: generate all slides for *task_id*.

    Called after the user confirms the outline.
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
            await _update_task_status(task_id, "failed")
    finally:
        _running_generations.discard(task_id)
        # Close streams when done
        from src.services.agent_service import _close_streams

        with contextlib.suppress(Exception):
            await _close_streams(task_id)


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

    async with async_session_maker() as session:
        task = await session.get(Task, task_id)
        if task is None:
            return {}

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
            "title": task.title,
            "scene_type": task.scene_type,
            "audience": task.audience,
            "style": task.style,
            "page_count": task.page_count,
            "user_brief": user_brief,
            "evidence_text": evidence_text,
            "outline_titles": outline_titles,
        }


async def _generate_slides_inner(task_id: str) -> None:
    await _emit_status(task_id, "slide_planning", "正在规划幻灯片页面结构")

    pages = await _get_outline_pages(task_id)
    task_context = await _get_task_context(task_id)

    # Limit to PRD BR-06 max page count
    pages = pages[:_MAX_PAGE_COUNT]
    total = len(pages)

    if total == 0:
        logger.warning("No outline pages found for slide generation", task_id=task_id)
        await _update_task_status(task_id, "completed")
        return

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
        await _generate_one_slide(task_id, page, task_context, total)
        await asyncio.sleep(0.2)  # brief pause between pages

    await _emit_status(task_id, "completed", "所有幻灯片生成完成")

    completion_msg = (
        f"已成功生成 {total} 页幻灯片！您可以在右侧查看预览和 HTML 代码。"
        f"{fallback_note}{image_note}"
    )
    await _save_assistant_message_slide(task_id, completion_msg)

    logger.info("Slide generation completed", task_id=task_id, total=total)


def start_slide_generation(task_id: str) -> None:
    """Schedule slide generation as a fire-and-forget asyncio task."""
    asyncio.create_task(generate_slides_for_task(task_id))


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
            await _update_task_status(task_id, "completed")


async def _regen_inner(task_id: str, index: int, instruction: str) -> None:
    await _emit_status(task_id, "regenerating", f"正在重新生成第 {index} 页")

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
    await _emit_status(task_id, "completed", f"第 {index} 页已重新生成")

    # Save an assistant message
    await _save_assistant_message_slide(task_id, f"第 {index} 页已更新，请在右侧查看新的预览。")


def start_slide_regeneration(task_id: str, index: int, instruction: str) -> None:
    """Schedule single-slide regeneration as a fire-and-forget asyncio task."""
    asyncio.create_task(regenerate_single_slide(task_id, index, instruction))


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
