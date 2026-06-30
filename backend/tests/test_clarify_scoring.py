"""Tests for clarification scoring engine."""

from __future__ import annotations

from src.workflow.brief_defaults import apply_brief_defaults
from src.workflow.clarify_scoring import ClarifyContext, assess_clarification, assess_mandatory_conditions
from src.workflow.schemas.artifacts import SourcePolicy, TaskBrief


def test_mandatory_topic_ambiguous() -> None:
    brief = apply_brief_defaults({}, user_message="做个ppt")
    reasons = assess_mandatory_conditions(brief, ClarifyContext(user_message="做个ppt"))
    assert any("主题" in r for r in reasons)


def test_mandatory_attachment_only_with_timely() -> None:
    brief = TaskBrief(
        topic="2025年市场趋势分析",
        purpose="汇报",
        sourcePolicy=SourcePolicy(allow_web=False, allow_uploads=True),
    )
    ctx = ClarifyContext(user_message="只用附件，分析今年最新市场数据")
    reasons = assess_mandatory_conditions(brief, ctx)
    assert any("时效" in r or "附件" in r for r in reasons)


def test_assess_limits_questions_to_six() -> None:
    brief = apply_brief_defaults({"title": "x"}, user_message="做个ppt")
    assessment = assess_clarification(brief, ClarifyContext(user_message="做个ppt"))
    assert len(assessment.ask_fields) <= 6


def test_skip_when_clear_brief() -> None:
    brief = TaskBrief(
        topic="量子计算入门讲义",
        scope="量子计算基础概念与应用",
        purpose="面向本科生的课程讲授",
        audience="本科生",
        slideCountTarget=10,
        defaultsAccepted=[],
    )
    assessment = assess_clarification(
        brief,
        ClarifyContext(user_message="为本科生做一份10页量子计算入门讲义，课堂讲授用"),
    )
    assert assessment.must_ask is False or len(assessment.ask_fields) <= 3
