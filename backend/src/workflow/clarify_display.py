"""Build Guide Mode display payloads for clarification (trace, brief summary, priorities)."""

from __future__ import annotations

from typing import Any

from src.workflow.clarify_scoring import (
    ClarifyAssessment,
    ClarifyContext,
    FIELD_LABELS,
    _is_topic_ambiguous,
    _needs_timely_web_but_attachments_only,
    _page_count_scope_mismatch,
    build_requirement_summary,
)
from src.workflow.schemas.artifacts import (
    BriefSummary,
    BriefSummaryFieldValue,
    ClarificationQuestion,
    ClarificationTraceEvent,
    DefaultSettingItem,
    FieldSource,
    RequirementSummaryItem,
    TaskBrief,
)

MAX_PRIORITY_QUESTIONS = 3

CORE_BRIEF_KEYS = frozenset(
    {"topic", "purpose", "audience", "slideCount", "style", "contentSource", "language"}
)

CORE_FIELD_TO_BRIEF_ATTR = {
    "topic": "topic",
    "purpose": "purpose",
    "audience": "audience",
    "slideCountTarget": "slide_count",
    "visualStyle": "style",
    "language": "language",
}

PRIORITY_ASK_ORDER = [
    "topic",
    "audience",
    "purpose",
    "sourcePolicy",
    "researchMode",
    "slideCountTarget",
]


def select_priority_ask_fields(
    assessment: ClarifyAssessment,
    brief: TaskBrief,
    ctx: ClarifyContext,
) -> list[str]:
    """Return up to 3 fields to ask, following product priority rules."""
    ask_set = set(assessment.ask_fields)
    result: list[str] = []

    def add(field: str) -> None:
        if field in result or len(result) >= MAX_PRIORITY_QUESTIONS:
            return
        if field == "topic":
            if field in ask_set or _is_topic_ambiguous(brief, ctx):
                result.append(field)
            return
        if field == "slideCountTarget":
            if field in ask_set and _page_count_scope_mismatch(brief, ctx):
                result.append(field)
            return
        if field in ("visualStyle", "tone", "language", "aspectRatio"):
            return
        if field in ask_set:
            result.append(field)

    for field in PRIORITY_ASK_ORDER:
        add(field)

    if _needs_timely_web_but_attachments_only(brief, ctx) and "sourcePolicy" not in result:
        add("sourcePolicy")

    for field in assessment.ask_fields:
        if len(result) >= MAX_PRIORITY_QUESTIONS:
            break
        if field not in result and field not in ("visualStyle", "tone", "language"):
            add(field)

    return result[:MAX_PRIORITY_QUESTIONS]


def _topic_in_user_message(topic: str, user_message: str) -> bool:
    t = (topic or "").strip()
    if not t or len(t) < 3:
        return False
    return t[: min(len(t), 20)] in user_message


def _infer_field_source(
    field_key: str,
    brief: TaskBrief,
    ctx: ClarifyContext,
    ask_fields: list[str],
) -> FieldSource:
    accepted = set(brief.defaults_accepted or [])
    internal_field = {
        "topic": "topic",
        "purpose": "purpose",
        "audience": "audience",
        "slideCount": "slideCountTarget",
        "style": "visualStyle",
        "language": "language",
        "contentSource": "sourcePolicy",
    }.get(field_key, field_key)

    if internal_field in ask_fields:
        return "missing"

    if field_key == "topic":
        if not brief.topic or brief.topic in ("未命名主题", ""):
            return "missing"
        if _topic_in_user_message(brief.topic, ctx.user_message):
            return "user"
        if "topic" in accepted:
            return "default"
        return "inferred"

    if field_key == "audience":
        if brief.audience in ("", "通用受众"):
            return "default" if "audience" in accepted else "missing"
        if "audience" in accepted:
            return "default"
        if brief.audience and brief.audience in ctx.user_message:
            return "user"
        return "inferred"

    if field_key == "purpose":
        if not (brief.purpose or "").strip():
            return "default" if "purpose" in accepted else "missing"
        if "purpose" in accepted:
            return "default"
        return "inferred"

    if field_key == "slideCount":
        if "slideCountTarget" in accepted:
            return "default"
        if str(brief.slide_count_target) in ctx.user_message:
            return "user"
        return "inferred"

    if field_key == "style":
        if "visualStyle" in accepted:
            return "default"
        return "inferred"

    if field_key == "language":
        if "language" in accepted:
            return "default"
        return "inferred"

    if field_key == "contentSource":
        if _needs_timely_web_but_attachments_only(brief, ctx):
            return "missing"
        if "sourcePolicy" in accepted or "researchMode" in accepted:
            return "default"
        return "inferred"

    return "default"


def _content_source_label(brief: TaskBrief, ctx: ClarifyContext) -> str:
    sp = brief.source_policy
    if ctx.has_uploads and sp.allow_uploads and sp.allow_web:
        return "联网检索 + 已上传文件"
    if ctx.has_uploads and sp.allow_uploads:
        return "基于已上传文件"
    if sp.allow_web:
        return "联网检索 + 用户输入"
    return "仅基于用户输入"


def build_brief_summary(
    brief: TaskBrief,
    ctx: ClarifyContext,
    ask_fields: list[str],
) -> BriefSummary:
    return BriefSummary(
        topic=BriefSummaryFieldValue(
            value=brief.topic or "待确认",
            source=_infer_field_source("topic", brief, ctx, ask_fields),
        ),
        purpose=BriefSummaryFieldValue(
            value=brief.purpose or "演示汇报",
            source=_infer_field_source("purpose", brief, ctx, ask_fields),
        ),
        audience=BriefSummaryFieldValue(
            value=brief.audience or "通用受众",
            source=_infer_field_source("audience", brief, ctx, ask_fields),
        ),
        slide_count=BriefSummaryFieldValue(
            value=brief.slide_count_target,
            source=_infer_field_source("slideCount", brief, ctx, ask_fields),
        ),
        style=BriefSummaryFieldValue(
            value=brief.visual_style or "简洁专业",
            source=_infer_field_source("style", brief, ctx, ask_fields),
        ),
        content_source=BriefSummaryFieldValue(
            value=_content_source_label(brief, ctx),
            source=_infer_field_source("contentSource", brief, ctx, ask_fields),
        ),
        language=BriefSummaryFieldValue(
            value=brief.language or "zh-CN",
            source=_infer_field_source("language", brief, ctx, ask_fields),
        ),
    )


def build_trace_events(
    brief: TaskBrief,
    assessment: ClarifyAssessment,
    ctx: ClarifyContext,
    *,
    has_questions: bool,
) -> list[ClarificationTraceEvent]:
    topic_ok = not _is_topic_ambiguous(brief, ctx)
    core_extracted = topic_ok and bool(brief.topic)

    events: list[ClarificationTraceEvent] = [
        ClarificationTraceEvent(
            title="已识别任务类型",
            detail="这是一个 PPT 生成任务，适合走通用演示文稿流程。",
            status="done",
        ),
        ClarificationTraceEvent(
            title="已提取核心需求",
            detail=(
                "已识别主题、页数、语言等基础信息。"
                if core_extracted
                else "正在从您的描述中提取主题与页数等基础信息。"
            ),
            status="done" if core_extracted else "active",
        ),
    ]

    if has_questions or assessment.mandatory_reasons:
        detail = (
            "受众和使用目的会影响大纲结构，因此需要优先确认。"
            if any(f in assessment.ask_fields for f in ("audience", "purpose", "topic"))
            else "还有少量关键信息需要您确认后即可继续。"
        )
        if assessment.mandatory_reasons:
            detail = assessment.mandatory_reasons[0]
        events.append(
            ClarificationTraceEvent(
                title="需要补充关键信息",
                detail=detail,
                status="active",
            )
        )
    else:
        events.append(
            ClarificationTraceEvent(
                title="需求已就绪",
                detail="关键信息已足够，可继续生成大纲。",
                status="done",
            )
        )

    return events


def build_default_settings(brief_summary: BriefSummary) -> list[DefaultSettingItem]:
    items: list[DefaultSettingItem] = []
    mapping = [
        ("slideCount", "页数", brief_summary.slide_count),
        ("style", "风格", brief_summary.style),
        ("language", "语言", brief_summary.language),
    ]
    for field, label, fv in mapping:
        if fv.source == "default":
            items.append(DefaultSettingItem(field=field, label=label, value=str(fv.value)))
    return items


def build_advanced_fields(summary: list[RequirementSummaryItem]) -> list[RequirementSummaryItem]:
    core_internal = {
        "topic",
        "purpose",
        "audience",
        "slideCountTarget",
        "visualStyle",
        "language",
        "sourcePolicy",
        "researchMode",
    }
    return [item for item in summary if item.field not in core_internal]


def enrich_clarification_form(
    form_data: dict[str, Any],
    brief: TaskBrief,
    ctx: ClarifyContext,
    assessment: ClarifyAssessment,
    priority_questions: list[ClarificationQuestion],
) -> dict[str, Any]:
    """Attach Guide Mode fields to a clarification form dict."""
    ask_fields = select_priority_ask_fields(assessment, brief, ctx)
    brief_summary = build_brief_summary(brief, ctx, ask_fields)
    trace = build_trace_events(
        brief,
        assessment,
        ctx,
        has_questions=bool(priority_questions),
    )
    summary = form_data.get("summary") or []
    advanced = build_advanced_fields(
        [RequirementSummaryItem.model_validate(x) if isinstance(x, dict) else x for x in summary]
        if summary
        else [RequirementSummaryItem.model_validate(x) for x in build_requirement_summary(brief)]
    )
    form_data["traceEvents"] = [e.model_dump(by_alias=True) for e in trace]
    form_data["briefSummary"] = brief_summary.model_dump(by_alias=True)
    form_data["priorityQuestions"] = [
        q.model_dump(by_alias=True) for q in priority_questions[:MAX_PRIORITY_QUESTIONS]
    ]
    form_data["defaultSettings"] = [
        d.model_dump(by_alias=True) for d in build_default_settings(brief_summary)
    ]
    form_data["advancedFields"] = [a.model_dump(by_alias=True) for a in advanced]
    return form_data
