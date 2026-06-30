"""Tests for Guide Mode clarification display builders."""

from src.workflow.clarify_display import (
    build_brief_summary,
    build_trace_events,
    select_priority_ask_fields,
)
from src.workflow.clarify_scoring import ClarifyContext, assess_clarification
from src.workflow.schemas.artifacts import TaskBrief


def test_select_priority_ask_fields_caps_at_three():
    brief = TaskBrief(topic="", purpose="", audience="通用受众")
    ctx = ClarifyContext(user_message="做个ppt")
    assessment = assess_clarification(brief, ctx)
    fields = select_priority_ask_fields(assessment, brief, ctx)
    assert len(fields) <= 3


def test_brief_summary_marks_default_slide_count():
    brief = TaskBrief(topic="AI 趋势", slide_count_target=8, audience="通用受众")
    ctx = ClarifyContext(user_message="AI 趋势 8页")
    assessment = assess_clarification(brief, ctx)
    fields = select_priority_ask_fields(assessment, brief, ctx)
    summary = build_brief_summary(brief, ctx, fields)
    assert summary.slide_count.value == 8


def test_trace_events_includes_processing_steps():
    brief = TaskBrief(topic="季度汇报", audience="管理层")
    ctx = ClarifyContext(user_message="季度汇报")
    assessment = assess_clarification(brief, ctx)
    events = build_trace_events(brief, assessment, ctx, has_questions=True)
    titles = [e.title for e in events]
    assert "已识别任务类型" in titles
    assert "已提取核心需求" in titles
    assert any(e.status == "active" for e in events)


def test_brief_summary_missing_source_for_ask_field():
    brief = TaskBrief(topic="ppt", purpose="")
    ctx = ClarifyContext(user_message="做个ppt")
    assessment = assess_clarification(brief, ctx)
    fields = select_priority_ask_fields(assessment, brief, ctx)
    summary = build_brief_summary(brief, ctx, fields)
    if "topic" in fields:
        assert summary.topic.source == "missing"
