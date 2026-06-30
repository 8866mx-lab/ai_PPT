"""Clarification node — scored field selection + card-style questions."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from typing import Any

from src.services import agent_service, llm_adapter
from src.services.agent_service import LLMCallError
from src.services.pipeline.clarify_trace_stream import (
    ClarifyGenerationError,
    emit_clarify_error,
    stream_clarify_trace_events,
)
from src.services.pipeline.prompts.clarification import CLARIFY_COMBINED_SYSTEM
from src.workflow.artifact_store import load_artifact, save_artifact
from src.workflow.brief_defaults import merge_brief_answers
from src.workflow.clarify_display import (
    MAX_PRIORITY_QUESTIONS,
    build_advanced_fields,
    build_brief_summary,
    build_default_settings,
    build_trace_events,
    select_priority_ask_fields,
)
from src.workflow.clarify_scoring import ClarifyContext, assess_clarification, build_requirement_summary
from src.workflow.clarify_templates import build_question_from_field
from src.workflow.schemas.artifacts import (
    ClarificationForm,
    ClarificationOption,
    ClarificationQuestion,
    ClarificationTraceEvent,
    RequirementSummaryItem,
    TaskBrief,
)

MAX_QUESTIONS = MAX_PRIORITY_QUESTIONS


def _parse_option_cards(raw_cards: list[Any]) -> list[ClarificationOption]:
    cards: list[ClarificationOption] = []
    for i, c in enumerate(raw_cards):
        if isinstance(c, str):
            oid = chr(ord("A") + i)
            cards.append(ClarificationOption(optionId=oid, label=c, description="", value=c))
        elif isinstance(c, dict):
            cards.append(
                ClarificationOption(
                    optionId=str(c.get("optionId") or chr(ord("A") + i)),
                    label=str(c.get("label") or ""),
                    description=str(c.get("description") or ""),
                    value=c.get("value"),
                )
            )
    return cards


def _parse_trace_events(raw: list[Any]) -> list[ClarificationTraceEvent]:
    events: list[ClarificationTraceEvent] = []
    for item in raw[:4]:
        if not isinstance(item, dict) or not item.get("title"):
            continue
        status = item.get("status")
        if status not in ("done", "active", "pending"):
            status = "done"
        events.append(
            ClarificationTraceEvent(
                title=str(item["title"]),
                detail=str(item.get("detail") or ""),
                status=status,
            )
        )
    return events


async def _stream_llm_trace(
    task_id: str,
    llm_trace: list[Any],
    *,
    has_questions: bool,
    prelude_started_ms: int,
) -> list[ClarificationTraceEvent]:
    trace = _parse_trace_events(llm_trace)
    if not trace:
        await emit_clarify_error(task_id)
        raise ClarifyGenerationError("LLM 未返回有效的 traceEvents")
    elapsed = max(0, int(time.monotonic() * 1000) - prelude_started_ms)
    return await stream_clarify_trace_events(
        task_id,
        trace,
        prelude_ms=elapsed,
        awaiting_user=has_questions,
    )


async def _stream_prelude_only(task_id: str, prelude_started_ms: int) -> list[ClarificationTraceEvent]:
    """Skip clarification — only close out the prelude line, no template steps."""
    from src.services.pipeline.prompts.clarification import (
        TRACE_PRELUDE_DETAIL,
        TRACE_PRELUDE_TITLE,
    )

    elapsed = max(0, int(time.monotonic() * 1000) - prelude_started_ms)
    prelude = ClarificationTraceEvent(
        title=TRACE_PRELUDE_TITLE,
        detail=TRACE_PRELUDE_DETAIL,
        status="done",
    )
    return await stream_clarify_trace_events(
        task_id,
        [prelude],
        prelude_ms=elapsed,
        awaiting_user=False,
    )


def _questions_from_assessment(
    brief: TaskBrief,
    assessment: Any,
    *,
    llm_questions: list[dict[str, Any]] | None = None,
) -> list[ClarificationQuestion]:
    if not assessment.ask_fields:
        return []

    llm_by_field = {str(q.get("field")): q for q in (llm_questions or [])}
    questions: list[ClarificationQuestion] = []
    total = len(assessment.ask_fields)

    for idx, field in enumerate(assessment.ask_fields[:MAX_QUESTIONS]):
        fs = next((f for f in assessment.field_scores if f.field == field), None)
        reason = fs.reason if fs else ""
        progress = round((idx + 1) / total * 100) if total else None

        raw = llm_by_field.get(field)
        if raw and raw.get("optionCards"):
            cards = _parse_option_cards(list(raw.get("optionCards") or []))
            questions.append(
                ClarificationQuestion(
                    questionId=str(raw.get("questionId") or f"q_{field}"),
                    field=field,
                    question=str(raw.get("question") or raw.get("groupTitle") or field),
                    groupTitle=str(raw.get("groupTitle") or raw.get("question") or field),
                    type="card_choice",
                    optionCards=cards,
                    reason=str(raw.get("reason") or reason),
                    required=bool(raw.get("required", False)),
                    skippable=bool(raw.get("skippable", True)),
                    progressHint=progress,
                )
            )
            continue

        template = build_question_from_field(field, reason=reason)
        cards = _parse_option_cards(template.get("optionCards") or [])
        qtype = template.get("type") or "text"
        questions.append(
            ClarificationQuestion(
                questionId=str(template.get("questionId") or f"q_{field}"),
                field=field,
                question=str(template.get("question") or ""),
                groupTitle=str(template.get("groupTitle") or ""),
                type=qtype,
                optionCards=cards,
                reason=str(template.get("reason") or reason),
                required=bool(template.get("required", False)),
                skippable=bool(template.get("skippable", True)),
                progressHint=progress,
            )
        )
    return questions


def _attach_guide_mode_fields(
    form: ClarificationForm,
    brief: TaskBrief,
    ctx: ClarifyContext,
    assessment: Any,
    priority_questions: list[ClarificationQuestion],
    *,
    trace_events: list[ClarificationTraceEvent] | None = None,
) -> ClarificationForm:
    ask_fields = select_priority_ask_fields(assessment, brief, ctx)
    brief_summary = build_brief_summary(brief, ctx, ask_fields)
    trace = trace_events if trace_events is not None else []
    return form.model_copy(
        update={
            "trace_events": trace,
            "brief_summary": brief_summary,
            "priority_questions": priority_questions[:MAX_PRIORITY_QUESTIONS],
            "default_settings": build_default_settings(brief_summary),
            "advanced_fields": build_advanced_fields(form.summary),
        }
    )


async def generate_clarification_form(
    session: Any,
    task_id: str,
    brief: TaskBrief,
    *,
    user_message: str = "",
    has_uploads: bool = False,
    conflict_hints: list[str] | None = None,
) -> ClarificationForm:
    ctx = ClarifyContext(
        user_message=user_message,
        has_uploads=has_uploads,
        conflict_hints=conflict_hints,
    )
    assessment = assess_clarification(brief, ctx)
    priority_field_names = select_priority_ask_fields(assessment, brief, ctx)
    assessment_for_questions = (
        replace(assessment, ask_fields=priority_field_names)
        if priority_field_names
        else assessment
    )
    summary = [RequirementSummaryItem.model_validate(x) for x in build_requirement_summary(brief)]

    prelude_started = int(time.monotonic() * 1000)

    if not assessment.must_ask:
        streamed_trace = await _stream_prelude_only(task_id, prelude_started)
        form = ClarificationForm(
            round=1,
            max_rounds=1,
            mode=brief.workflow_mode,
            questions=[],
            summary=summary,
            mandatoryReasons=[],
            skipped=True,
        )
        form = _attach_guide_mode_fields(
            form, brief, ctx, assessment, [], trace_events=streamed_trace
        )
        await save_artifact(session, task_id, "clarification", form, version=1, confirmed=False)
        return form

    if llm_adapter.is_using_fallback():
        await emit_clarify_error(task_id)
        raise ClarifyGenerationError("LLM 未配置或不可用")

    llm_questions: list[dict[str, Any]] = []
    llm_trace_raw: list[Any] = []
    intro_message = ""
    payload = {
        "brief": brief.model_dump_public(),
        "askFields": priority_field_names or assessment.ask_fields,
        "mandatoryReasons": assessment.mandatory_reasons,
        "fieldScores": [
            {"field": f.field, "score": f.score, "reason": f.reason} for f in assessment.field_scores[:10]
        ],
        "userMessage": user_message[:2000],
    }
    try:
        raw = await agent_service._call_llm_json(
            user_content=json.dumps(payload, ensure_ascii=False),
            system_prompt=CLARIFY_COMBINED_SYSTEM,
            fallback_key="clarifying",
        )
        llm_questions = list(raw.get("questions") or [])[:MAX_QUESTIONS]
        trace_raw = raw.get("traceEvents") or raw.get("trace_events")
        if isinstance(trace_raw, list):
            llm_trace_raw = trace_raw
        intro_raw = raw.get("introMessage") or raw.get("intro_message")
        if isinstance(intro_raw, str):
            intro_message = intro_raw.strip()
    except (LLMCallError, Exception):
        await emit_clarify_error(task_id)
        raise ClarifyGenerationError("澄清阶段 LLM 调用失败") from None

    questions = _questions_from_assessment(brief, assessment_for_questions, llm_questions=llm_questions)
    if not questions:
        await emit_clarify_error(task_id)
        raise ClarifyGenerationError("未能生成澄清问题")

    streamed_trace = await _stream_llm_trace(
        task_id,
        llm_trace_raw,
        has_questions=True,
        prelude_started_ms=prelude_started,
    )

    form = ClarificationForm(
        round=1,
        max_rounds=1,
        mode=brief.workflow_mode,
        questions=questions,
        summary=summary,
        mandatoryReasons=assessment.mandatory_reasons,
        skipped=False,
        intro_message=intro_message,
    )
    form = _attach_guide_mode_fields(
        form, brief, ctx, assessment, questions, trace_events=streamed_trace
    )
    if intro_message:
        from src.workflow.agent_timeline import emit_agent_narration
        from src.workflow.stages import TaskStage

        await emit_agent_narration(
            task_id,
            role="coordinator",
            text=intro_message,
            stage=TaskStage.CLARIFYING.value,
        )
    await save_artifact(session, task_id, "clarification", form, version=1, confirmed=False)
    return form


async def apply_clarification_answers(
    session: Any,
    task_id: str,
    answers: dict[str, Any],
) -> TaskBrief:
    brief_data = await load_artifact(session, task_id, "brief", version=0, model=TaskBrief)
    if brief_data is None:
        brief_data = TaskBrief(topic="")
    brief = merge_brief_answers(brief_data, answers)
    await save_artifact(session, task_id, "brief", brief, version=0, confirmed=False)
    return brief


async def acknowledge_without_questions(task_id: str, brief: TaskBrief, user_message: str) -> str:
    summary = build_requirement_summary(brief)
    defaults = [x["label"] for x in summary if x.get("isDefault")]
    understanding = {
        "scene_type": "general",
        "audience": brief.audience,
        "page_count": brief.slide_count_target,
        "style": brief.visual_style,
        "title": brief.topic,
        "tone": brief.tone,
        "defaults_applied": defaults[:6],
    }
    return await agent_service._stage_clarify(user_message, understanding)


async def load_clarification_form(session: Any, task_id: str) -> ClarificationForm | None:
    form = await load_artifact(session, task_id, "clarification", version=1, model=ClarificationForm)
    if form is None:
        return None
    return await ensure_guide_mode_on_form(session, task_id, form)


async def ensure_guide_mode_on_form(
    session: Any,
    task_id: str,
    form: ClarificationForm,
) -> ClarificationForm:
    """Backfill Guide Mode fields for older clarification artifacts."""
    if form.trace_events and form.brief_summary:
        return form
    brief = await load_artifact(session, task_id, "brief", version=0, model=TaskBrief)
    if brief is None:
        return form
    from src.db.models import UploadedFile
    from sqlalchemy import func, select

    upload_count = 0
    try:
        r = await session.execute(
            select(func.count()).select_from(UploadedFile).where(UploadedFile.task_id == task_id)
        )
        upload_count = int(r.scalar() or 0)
    except Exception:
        upload_count = 0
    ctx = ClarifyContext(user_message="", has_uploads=upload_count > 0)
    assessment = assess_clarification(brief, ctx)
    priority_qs = form.priority_questions or form.questions[:MAX_PRIORITY_QUESTIONS]
    return _attach_guide_mode_fields(form, brief, ctx, assessment, list(priority_qs))
