"""Agent state machine: understanding → clarifying → planning → collecting
→ summarizing → outlining → awaiting_outline_confirm.

SSE pub/sub: per-connection asyncio.Queue.  The agent background coroutine
broadcasts events; GET /stream endpoints subscribe to these queues.

Business rules:
- BR-01: stages are sequential, no skipping.
- BR-05: clarification ≤3 rounds (MVP: 0 rounds — agent proceeds automatically).
- Key absent → fallback mock responses (degraded acceptance).
- Search key absent → skip web search, record "跳过联网检索" in evidence.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import uuid
from typing import Any

from pycore.core.logger import get_logger
from src.db.session import async_session_maker
from src.services import llm_adapter, search_adapter
from src.services.llm_adapter import LLMCallError
from src.services import prompts as ppt_prompts
from src.utils.status_mapping import status_to_ui_step
from src.workflow.service import transition_task_by_id
from src.workflow.stages import TaskStage
from src.workflow.transitions import TransitionContext

logger = get_logger()

# ---------------------------------------------------------------------------
# SSE pub/sub
# ---------------------------------------------------------------------------

# task_id → list of subscriber queues (each SSE connection gets its own queue)
_task_queues: dict[str, list[asyncio.Queue[dict[str, Any] | None]]] = {}


def subscribe_task_stream(task_id: str) -> asyncio.Queue[dict[str, Any] | None]:
    """Register a new SSE subscriber and return its queue."""
    q: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=200)
    _task_queues.setdefault(task_id, []).append(q)
    return q


def unsubscribe_task_stream(
    task_id: str, q: asyncio.Queue[dict[str, Any] | None]
) -> None:
    """Remove an SSE subscriber queue."""
    queues = _task_queues.get(task_id, [])
    with contextlib.suppress(ValueError):
        queues.remove(q)
    if not queues:
        _task_queues.pop(task_id, None)


async def _broadcast(task_id: str, event_type: str, data: dict[str, Any]) -> None:
    """Push an SSE event to all active subscribers for *task_id*."""
    payload: dict[str, Any] = {"event": event_type, "data": data}
    for q in list(_task_queues.get(task_id, [])):
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:
            logger.warning("SSE queue full; dropping event", task_id=task_id)


async def _close_streams(task_id: str) -> None:
    """Send None sentinel to every subscriber → they will close their connections."""
    for q in list(_task_queues.get(task_id, [])):
        with contextlib.suppress(asyncio.QueueFull):
            q.put_nowait(None)


# ---------------------------------------------------------------------------
# DB helpers (each uses its own session for background-task safety)
# ---------------------------------------------------------------------------


async def _emit_status(task_id: str, stage: TaskStage, message: str, **kwargs: Any) -> None:
    patch = kwargs.pop("stage_progress_patch", None)
    stage_progress = {"message": message}
    if isinstance(patch, dict):
        stage_progress.update(patch)
    result = await transition_task_by_id(
        task_id,
        stage,
        context=kwargs.pop("context", None),
        progress=kwargs.pop("progress", None),
        stage_progress_patch=stage_progress,
        set_research_skipped=kwargs.pop("set_research_skipped", None),
        bump_brief_version=kwargs.pop("bump_brief_version", False),
        last_error=kwargs.pop("last_error", None),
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


async def _patch_task_meta(
    task_id: str,
    *,
    title: str | None = None,
    scene_type: str | None = None,
    audience: str | None = None,
    style: str | None = None,
    page_count: int | None = None,
) -> None:
    from sqlalchemy import update

    from src.db.models import Task

    values: dict[str, Any] = {}
    if title is not None:
        values["title"] = title
    if scene_type is not None:
        values["scene_type"] = scene_type
    if audience is not None:
        values["audience"] = audience
    if style is not None:
        values["style"] = style
    if page_count is not None:
        values["page_count"] = page_count

    if not values:
        return

    async with async_session_maker() as session:
        await session.execute(update(Task).where(Task.id == task_id).values(**values))
        await session.commit()


async def _save_assistant_message(task_id: str, content: str) -> None:
    from src.db.models import Message

    async with async_session_maker() as session:
        msg = Message(task_id=task_id, role="assistant", content=content)
        session.add(msg)
        await session.commit()


async def _save_plan_steps(task_id: str, steps: list[dict[str, str]]) -> None:
    from sqlalchemy import delete

    from src.db.models import TaskPlanStep

    async with async_session_maker() as session:
        await session.execute(
            delete(TaskPlanStep).where(TaskPlanStep.task_id == task_id)
        )
        for i, step in enumerate(steps, start=1):
            session.add(
                TaskPlanStep(
                    task_id=task_id,
                    step_index=i,
                    name=step.get("name", f"步骤 {i}"),
                    description=step.get("description", ""),
                    status="pending",
                )
            )
        await session.commit()


async def _update_step_status(task_id: str, step_index: int, status: str) -> None:
    from sqlalchemy import update

    from src.db.models import TaskPlanStep

    async with async_session_maker() as session:
        await session.execute(
            update(TaskPlanStep)
            .where(
                TaskPlanStep.task_id == task_id,
                TaskPlanStep.step_index == step_index,
            )
            .values(status=status)
        )
        await session.commit()


async def _save_evidence(
    task_id: str,
    summary_points: list[dict[str, Any]],
    search_results: list[dict[str, str]],
    *,
    search_skipped: bool = False,
) -> None:
    from sqlalchemy import delete

    from src.db.models import EvidenceSource

    async with async_session_maker() as session:
        await session.execute(
            delete(EvidenceSource).where(EvidenceSource.task_id == task_id)
        )
        if search_skipped:
            session.add(
                EvidenceSource(
                    id=str(uuid.uuid4()),
                    task_id=task_id,
                    type="web_search",
                    title="联网检索已跳过",
                    summary="检索已跳过（SEARCH_API_KEY 未配置）",
                    source_url=None,
                    file_path=None,
                )
            )
        else:
            for r in search_results:
                session.add(
                    EvidenceSource(
                        id=str(uuid.uuid4()),
                        task_id=task_id,
                        type="web_search",
                        title=r.get("title", ""),
                        summary=r.get("snippet", ""),
                        source_url=r.get("url") or None,
                        file_path=None,
                    )
                )
        # Also persist summary_points as a special "summary" source
        combined = "; ".join(p.get("text", "") for p in summary_points)
        if combined:
            session.add(
                EvidenceSource(
                    id=str(uuid.uuid4()),
                    task_id=task_id,
                    type="web_search",
                    title="归纳摘要",
                    summary=combined,
                    source_url=None,
                    file_path=None,
                )
            )
        await session.commit()


async def _save_outline(task_id: str, pages: list[dict[str, Any]]) -> None:
    from sqlalchemy import delete

    from src.db.models import OutlinePage

    async with async_session_maker() as session:
        await session.execute(
            delete(OutlinePage).where(OutlinePage.task_id == task_id)
        )
        for i, page in enumerate(pages, start=1):
            session.add(
                OutlinePage(
                    id=str(uuid.uuid4()),
                    task_id=task_id,
                    index=i,
                    title=page.get("title", f"第 {i} 页"),
                    bullet_points=page.get("bullet_points", []),
                    sort_order=i,
                )
            )
        await session.commit()


# ---------------------------------------------------------------------------
# LLM-powered stage helpers
# ---------------------------------------------------------------------------


def _try_parse_json(text: str) -> dict[str, Any]:
    """Try to parse JSON from LLM output (may contain markdown fences)."""
    text = text.strip()
    # Strip markdown code fences if present
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(
            line for line in lines if not line.startswith("```")
        ).strip()
    try:
        result = json.loads(text)
        if isinstance(result, dict):
            return result
        return {}
    except (json.JSONDecodeError, ValueError):
        return {}


async def _call_llm_json(
    *,
    user_content: str,
    system_prompt: str,
    fallback_key: str,
) -> dict[str, Any]:
    """Call Kimi and parse JSON; retry once when key is configured."""
    retry_suffix = ""
    for attempt in range(2):
        raw = await llm_adapter.chat_completion(
            [{"role": "user", "content": user_content + retry_suffix}],
            system_prompt=system_prompt,
            fallback_key=fallback_key,
        )
        parsed = _try_parse_json(raw)
        if parsed:
            return parsed
        retry_suffix = "\n\n请只输出纯 JSON 对象，禁止 markdown 代码块或额外说明。"
        logger.warning("LLM JSON parse failed", stage=fallback_key, attempt=attempt + 1)

    if llm_adapter.is_using_fallback():
        return json.loads(llm_adapter._FALLBACKS[fallback_key])
    raise LLMCallError(f"{fallback_key} 阶段未能从 Kimi 获得有效 JSON")


async def _stage_understanding(user_message: str) -> dict[str, Any]:
    """Call LLM to extract task metadata from the user message."""
    return await _call_llm_json(
        user_content=user_message,
        system_prompt=ppt_prompts.UNDERSTANDING_SYSTEM,
        fallback_key="understanding",
    )


async def _stage_clarify(user_message: str, understanding: dict[str, Any]) -> str:
    """Generate a brief clarifying acknowledgement message (MVP: 0 rounds)."""
    # MVP: always proceed without asking, just confirm understanding
    prompt = (
        f"【用户原始需求】\n{user_message}\n\n"
        f"场景：{understanding.get('scene_type', 'general')}，"
        f"受众：{understanding.get('audience', '通用')}，"
        f"页数：{understanding.get('page_count', 8)}，"
        f"风格：{understanding.get('style', '简洁专业')}，"
        f"标题：{understanding.get('title', '')}"
    )
    return await llm_adapter.chat_completion(
        [{"role": "user", "content": prompt}],
        system_prompt=ppt_prompts.CLARIFY_SYSTEM,
        fallback_key="clarifying",
    )


async def _stage_planning(
    user_message: str, understanding: dict[str, Any]
) -> list[dict[str, str]]:
    """Generate Planner task steps via LLM."""
    prompt = (
        f"任务：{user_message}\n"
        f"场景：{understanding.get('scene_type','general')}，"
        f"受众：{understanding.get('audience','通用')}，"
        f"页数：{understanding.get('page_count',8)}"
    )
    parsed = await _call_llm_json(
        user_content=prompt,
        system_prompt=ppt_prompts.PLANNING_SYSTEM,
        fallback_key="planning",
    )
    steps: list[dict[str, str]] = parsed.get("steps", [])
    if not steps and llm_adapter.is_using_fallback():
        fallback = json.loads(llm_adapter._FALLBACKS["planning"])
        steps = fallback.get("steps", [])
    if not steps:
        raise LLMCallError("planning 阶段未能从 Kimi 获得有效步骤")
    return steps


async def _stage_summarize(
    user_message: str, search_results: list[dict[str, str]]
) -> list[dict[str, Any]]:
    """Use LLM to summarize search results (or user brief alone) into evidence points."""
    if not search_results:
        content = ppt_prompts.build_evidence_block(user_message, [], None)
        system_prompt = ppt_prompts.SUMMARIZE_USER_ONLY_SYSTEM
    else:
        content = ppt_prompts.build_evidence_block(user_message, [], search_results)
        system_prompt = ppt_prompts.SUMMARIZE_SYSTEM

    parsed = await _call_llm_json(
        user_content=content,
        system_prompt=system_prompt,
        fallback_key="summarizing",
    )
    points: list[dict[str, Any]] = parsed.get("summary_points", [])
    if not points and llm_adapter.is_using_fallback():
        fallback = json.loads(llm_adapter._FALLBACKS["summarizing"])
        points = fallback.get("summary_points", [])
    if not points:
        raise LLMCallError("summarizing 阶段未能从 Kimi 获得有效要点")
    return points


async def _stage_outline(
    user_message: str,
    understanding: dict[str, Any],
    summary_points: list[dict[str, Any]],
    search_results: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    """Generate slide outline via LLM."""
    page_count = int(understanding.get("page_count", 8) or 8)
    prompt = ppt_prompts.outline_user_prompt(
        user_message, understanding, summary_points, search_results
    )
    parsed = await _call_llm_json(
        user_content=prompt,
        system_prompt=ppt_prompts.outline_system(page_count),
        fallback_key="outlining",
    )
    pages: list[dict[str, Any]] = parsed.get("pages", [])
    if not pages and llm_adapter.is_using_fallback():
        fallback = json.loads(llm_adapter._FALLBACKS["outlining"])
        pages = fallback.get("pages", [])
    if not pages:
        raise LLMCallError("outlining 阶段未能从 Kimi 获得有效大纲")
    return pages


# ---------------------------------------------------------------------------
# Main agent coroutine
# ---------------------------------------------------------------------------

# Track running agents per task so we don't double-start
_running_agents: set[str] = set()


async def run_agent(task_id: str, user_message: str) -> None:
    """Execute the full monolithic agent pipeline for *task_id*.

    DEPRECATED — not on the production path. ``message_service.send_message`` calls
    ``start_agent_task`` → orchestrator granular nodes instead. This entry remains
    for tests and legacy reference only.
    """
    if task_id in _running_agents:
        logger.warning("Agent already running for task", task_id=task_id)
        return

    _running_agents.add(task_id)
    try:
        await _run_agent_inner(task_id, user_message)
    except Exception as exc:
        logger.error("Agent pipeline crashed", task_id=task_id, error_msg=str(exc))
        err_msg = f"Agent 处理失败：{exc}"
        with contextlib.suppress(Exception):
            await _emit_status(
                task_id,
                TaskStage.FAILED_RETRYABLE,
                err_msg,
                last_error={"code": 500, "message": err_msg},
            )
            await _save_assistant_message(task_id, err_msg)
            await _broadcast(
                task_id,
                "status",
                {
                    "status": "failed",
                    "current_stage": TaskStage.FAILED_RETRYABLE.value,
                    "ui_step": status_to_ui_step("failed"),
                    "message": err_msg,
                },
            )
            await _broadcast(
                task_id,
                "agent_error",
                {"code": 500, "message": err_msg},
            )
    finally:
        _running_agents.discard(task_id)


async def run_agent_pipeline_for_orchestrator(
    task_id: str,
    user_message: str,
    *,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Entry for workflow orchestrator — runs agent without in-memory dedup."""
    await _run_agent_inner(task_id, user_message)
    from sqlalchemy import func, select

    from src.db.models import OutlinePage

    async with async_session_maker() as session:
        count = await session.scalar(
            select(func.count()).select_from(OutlinePage).where(OutlinePage.task_id == task_id)
        )
    return {"page_count": int(count or 0), "progress": 0.55, "run_id": run_id}


async def _run_agent_inner(task_id: str, user_message: str) -> None:
    """Monolithic pre-outline agent coroutine (legacy).

    DEPRECATED — production uses orchestrator nodes + pipeline/*.py. Called only by
    ``run_agent`` and ``run_agent_pipeline_for_orchestrator`` (orphan node path).
    """
    await _emit_status(task_id, TaskStage.INTENT_PARSED, "正在理解任务需求")
    understanding = await _stage_understanding(user_message)

    # Extract and persist task metadata
    scene_type = str(understanding.get("scene_type", "general"))
    audience = str(understanding.get("audience", ""))
    style = str(understanding.get("style", ""))
    page_count = int(understanding.get("page_count", 8) or 8)
    title = str(understanding.get("title", ""))

    await _patch_task_meta(
        task_id,
        scene_type=scene_type,
        audience=audience,
        style=style,
        page_count=page_count,
        title=title if title else None,
    )

    await asyncio.sleep(0.3)

    # ---- Stage: clarifying ----
    await _emit_status(task_id, TaskStage.CLARIFYING, "正在澄清需求细节")
    clarify_msg = await _stage_clarify(user_message, understanding)
    await _save_assistant_message(task_id, clarify_msg)

    await _emit_status(
        task_id,
        TaskStage.REQUIREMENT_CONFIRMED,
        "需求已确认",
        bump_brief_version=True,
        progress=0.15,
    )
    from src.workflow.checkpoints import create_checkpoint_by_task_id

    await create_checkpoint_by_task_id(task_id, stage=TaskStage.REQUIREMENT_CONFIRMED)

    await asyncio.sleep(0.5)

    # ---- Stage: planning ----
    await _emit_status(task_id, TaskStage.RESEARCH_PLANNED, "正在规划任务步骤")
    steps = await _stage_planning(user_message, understanding)
    await _save_plan_steps(task_id, steps)

    # Emit plan_step events with running → done progression
    for i, step in enumerate(steps, start=1):
        await _update_step_status(task_id, i, "running")
        await _broadcast(
            task_id,
            "plan_step",
            {"step_index": i, "name": step["name"], "status": "running"},
        )
        await asyncio.sleep(0.2)
        await _update_step_status(task_id, i, "done")
        await _broadcast(
            task_id,
            "plan_step",
            {"step_index": i, "name": step["name"], "status": "done"},
        )

    await asyncio.sleep(0.2)

    # ---- Stage: collecting ----
    search_skipped = not search_adapter.is_search_available()
    if search_skipped:
        await _emit_status(
            task_id,
            TaskStage.EVIDENCE_READY,
            "联网检索已跳过，进入证据整理",
            set_research_skipped=True,
            context=TransitionContext(research_skipped=True),
            progress=0.35,
        )
        search_results: list[dict[str, str]] = []
    else:
        await _emit_status(task_id, TaskStage.RESEARCHING, "正在联网检索素材")
        search_query = (
            f"{title} {user_message}".strip() if title else user_message
        )
        search_results = await search_adapter.web_search(search_query, count=8)
        await _emit_status(
            task_id,
            TaskStage.EVIDENCE_READY,
            "证据材料已就绪",
            progress=0.45,
        )

    await asyncio.sleep(0.3)

    # ---- Stage: summarizing (within EVIDENCE_READY) ----
    summary_points = await _stage_summarize(user_message, search_results)
    await _save_evidence(
        task_id, summary_points, search_results, search_skipped=search_skipped
    )
    await create_checkpoint_by_task_id(
        task_id,
        stage=TaskStage.EVIDENCE_READY,
        artifact_refs={"search_skipped": search_skipped},
    )

    await asyncio.sleep(0.3)

    # ---- Stage: outlining ----
    await _emit_status(task_id, TaskStage.OUTLINE_GENERATED, "正在生成大纲")
    pages = await _stage_outline(
        user_message, understanding, summary_points, search_results
    )
    await _save_outline(task_id, pages)
    await create_checkpoint_by_task_id(
        task_id,
        stage=TaskStage.OUTLINE_GENERATED,
        artifact_refs={"page_count": len(pages)},
    )

    await asyncio.sleep(0.3)

    # ---- Awaiting outline confirm (same stage, flag in stage_progress) ----
    await _emit_status(
        task_id,
        TaskStage.OUTLINE_GENERATED,
        "大纲已生成，请确认后继续",
        stage_progress_patch={"awaiting_outline_confirm": True},
        progress=0.55,
    )

    # Notify user via assistant message
    search_note = "" if not search_skipped else "\n> ⚠️ 联网检索已跳过（SEARCH_API_KEY 未配置）。"
    fallback_note = (
        "\n> ⚠️ LLM Key 未配置，内容为降级占位，实际使用请在「系统设置」配置 API Key。"
        if llm_adapter.is_using_fallback()
        else ""
    )
    confirm_msg = (
        f"已为您生成 {len(pages)} 页大纲。"
        f"请在上方大纲卡片中检查页面结构，确认无误后点击「确认大纲」开始逐页生成。"
        f"{search_note}{fallback_note}"
    )
    await _save_assistant_message(task_id, confirm_msg)

    logger.info("Agent pipeline completed", task_id=task_id)


def start_agent_task(task_id: str, user_message: str) -> None:
    """Schedule agent via workflow orchestrator (DB lease + idempotency)."""
    from src.workflow.orchestrator import schedule_advance

    schedule_advance(task_id, user_message=user_message)


# ---------------------------------------------------------------------------
# Read helpers (for /plan-steps and /evidence endpoints)
# ---------------------------------------------------------------------------


async def get_plan_steps_data(task_id: str) -> list[dict[str, Any]]:
    from sqlalchemy import select

    from src.db.models import TaskPlanStep

    async with async_session_maker() as session:
        stmt = (
            select(TaskPlanStep)
            .where(TaskPlanStep.task_id == task_id)
            .order_by(TaskPlanStep.step_index)
        )
        rows = (await session.scalars(stmt)).all()
        return [
            {
                "id": r.id,
                "step_index": r.step_index,
                "name": r.name,
                "description": r.description,
                "status": r.status,
            }
            for r in rows
        ]


async def get_evidence_data(task_id: str) -> dict[str, Any]:
    from sqlalchemy import select

    from src.db.models import EvidenceSource

    async with async_session_maker() as session:
        stmt = select(EvidenceSource).where(EvidenceSource.task_id == task_id)
        rows = (await session.scalars(stmt)).all()

    summary_sources = [r for r in rows if r.title == "归纳摘要"]
    other_sources = [r for r in rows if r.title != "归纳摘要"]

    # Build summary_points from the "归纳摘要" row's summary text
    summary_points: list[dict[str, Any]] = []
    for r in summary_sources:
        for text in r.summary.split("; "):
            text = text.strip()
            if text:
                summary_points.append(
                    {"text": text, "source": "归纳摘要", "confidence": 0.85}
                )

    sources = [
        {
            "id": r.id,
            "type": r.type,
            "title": r.title,
            "summary": r.summary,
            "source_url": r.source_url,
            "file_path": r.file_path,
        }
        for r in other_sources
    ]

    return {"summary_points": summary_points, "sources": sources}
