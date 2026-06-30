"""Clarification scoring — decide which fields must be asked vs defaulted."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from src.workflow.schemas.artifacts import TaskBrief

# 字段 → 对返工影响权重
FIELD_REWORK_IMPACT: dict[str, int] = {
    "topic": 5,
    "scope": 4,
    "purpose": 5,
    "audience": 4,
    "usageContext": 3,
    "slideCountTarget": 4,
    "language": 2,
    "tone": 2,
    "researchMode": 4,
    "sourcePolicy": 4,
    "requireCitations": 3,
    "narrativePreference": 3,
    "visualStyle": 4,
    "brandConstraints": 3,
    "aspectRatio": 2,
    "chartRequirements": 2,
    "speakerNotesRequired": 1,
    "exportTargets": 1,
    "deadline": 2,
}

FIELD_LABELS: dict[str, str] = {
    "topic": "主题",
    "scope": "范围",
    "purpose": "目标",
    "audience": "受众",
    "usageContext": "使用场景",
    "slideCountTarget": "页数",
    "language": "语言",
    "tone": "语气",
    "researchMode": "研究深度",
    "sourcePolicy": "资料来源",
    "requireCitations": "引用要求",
    "narrativePreference": "叙事结构",
    "visualStyle": "视觉风格",
    "brandConstraints": "品牌约束",
    "aspectRatio": "画幅",
    "chartRequirements": "图表需求",
    "speakerNotesRequired": "备注需求",
    "exportTargets": "导出格式",
    "deadline": "截止时间",
}

HIGH_RISK_KEYWORDS = re.compile(
    r"政策|法规|合规|财务|投资|医疗|法律|诉讼|监管|汇率|股价|疫情|选举|战争|制裁",
    re.I,
)
TIMELY_KEYWORDS = re.compile(r"最新|今年|202[4-9]|实时|当前|近期|趋势|市场数据", re.I)
ATTACHMENT_ONLY_KEYWORDS = re.compile(r"只用附件|仅附件|不要联网|不上网|仅用上传", re.I)
GENERIC_TOPIC = re.compile(r"^(ppt|幻灯片|演示|汇报|课件|未命名|一份|做个|帮我做)", re.I)


@dataclass
class ClarifyContext:
    user_message: str = ""
    has_uploads: bool = False
    conflict_hints: list[str] | None = None


@dataclass
class FieldScore:
    field: str
    score: float
    reason: str
    can_default: bool


@dataclass
class ClarifyAssessment:
    must_ask: bool
    mandatory_reasons: list[str]
    field_scores: list[FieldScore]
    ask_fields: list[str]
    conflict_penalty: float
    high_risk_factor: float


def _is_topic_ambiguous(brief: TaskBrief, ctx: ClarifyContext) -> bool:
    topic = (brief.topic or "").strip()
    if not topic or topic in ("未命名主题", "..."):
        return True
    if len(topic) < 4 or GENERIC_TOPIC.match(topic):
        return True
    if not (brief.purpose or "").strip():
        return True
    return False


def _has_material_conflict(brief: TaskBrief, ctx: ClarifyContext) -> bool:
    if ctx.conflict_hints:
        return True
    msg = ctx.user_message
    if "冲突" in msg or "矛盾" in msg:
        return True
    if ctx.has_uploads and ATTACHMENT_ONLY_KEYWORDS.search(msg) and TIMELY_KEYWORDS.search(msg):
        return True
    return False


def _needs_timely_web_but_attachments_only(brief: TaskBrief, ctx: ClarifyContext) -> bool:
    msg = ctx.user_message
    sp = brief.source_policy
    attachments_only = ATTACHMENT_ONLY_KEYWORDS.search(msg) or (
        sp is not None and sp.allow_uploads and not sp.allow_web
    )
    return bool(attachments_only and TIMELY_KEYWORDS.search(msg))


def _high_risk_missing_calibration(brief: TaskBrief, ctx: ClarifyContext) -> bool:
    text = f"{brief.topic} {brief.purpose} {ctx.user_message}"
    if not HIGH_RISK_KEYWORDS.search(text):
        return False
    has_region = bool(re.search(r"中国|美国|欧洲|亚太|全球|国内|海外|省|市", text))
    has_time = bool(re.search(r"20\d{2}|今年|本季度|本月|Q[1-4]", text))
    return not (has_region and has_time)


def _page_count_scope_mismatch(brief: TaskBrief, ctx: ClarifyContext) -> bool:
    target = brief.slide_count_target
    text_len = len(ctx.user_message.strip())
    scope = (brief.scope or brief.topic or "").strip()
    if target >= 15 and text_len < 30 and len(scope) < 20:
        return True
    if target <= 5 and text_len > 400:
        return True
    return target < brief.slide_count_min or target > brief.slide_count_max


def assess_mandatory_conditions(brief: TaskBrief, ctx: ClarifyContext) -> list[str]:
    reasons: list[str] = []
    if _is_topic_ambiguous(brief, ctx):
        reasons.append("主题或交付目标无法唯一判断")
    if _has_material_conflict(brief, ctx):
        reasons.append("用户材料与 prompt 存在冲突")
    if _needs_timely_web_but_attachments_only(brief, ctx):
        reasons.append("需要时效数据但要求仅使用附件")
    if _high_risk_missing_calibration(brief, ctx):
        reasons.append("高风险内容缺少地区、时间或口径")
    if _page_count_scope_mismatch(brief, ctx):
        reasons.append("目标页数与内容范围明显不匹配")
    return reasons


def _field_missing_score(field: str, brief: TaskBrief, ctx: ClarifyContext) -> FieldScore | None:
    impact = FIELD_REWORK_IMPACT.get(field, 1)
    accepted = set(brief.defaults_accepted or [])
    reason = ""
    missing = False

    if field == "topic":
        missing = not brief.topic or brief.topic in ("未命名主题", "")
        reason = "主题不明确"
    elif field == "scope":
        missing = field in accepted or not (brief.scope or "").strip()
        reason = "范围未界定"
    elif field == "purpose":
        missing = not (brief.purpose or "").strip() or field in accepted
        reason = "交付目标不清"
    elif field == "audience":
        missing = field in accepted or brief.audience in ("", "通用受众")
        reason = "受众未指定"
    elif field == "usageContext":
        missing = field in accepted
        reason = "使用场景未确认"
    elif field == "slideCountTarget":
        missing = field in accepted or _page_count_scope_mismatch(brief, ctx)
        reason = "页数与范围需确认"
    elif field == "language":
        missing = field in accepted
        reason = "语言未指定"
    elif field == "tone":
        missing = field in accepted
        reason = "语气未指定"
    elif field == "researchMode":
        missing = field in accepted
        reason = "研究深度未确认"
    elif field == "sourcePolicy":
        missing = field in accepted or _needs_timely_web_but_attachments_only(brief, ctx)
        reason = "资料来源策略需确认"
    elif field == "requireCitations":
        missing = field in accepted
        reason = "引用要求未确认"
    elif field == "narrativePreference":
        missing = field in accepted
        reason = "叙事结构未确认"
    elif field == "visualStyle":
        missing = field in accepted
        reason = "视觉风格未确认"
    elif field == "brandConstraints":
        missing = field in accepted and not brief.brand_constraints
        reason = "品牌约束未确认"
    elif field == "aspectRatio":
        missing = field in accepted
        reason = "画幅未确认"
    elif field == "chartRequirements":
        missing = field in accepted
        reason = "图表需求未确认"
    elif field == "speakerNotesRequired":
        missing = field in accepted
        reason = "备注需求未确认"
    elif field == "exportTargets":
        missing = field in accepted
        reason = "导出格式未确认"
    elif field == "deadline":
        missing = field in accepted and not brief.deadline
        reason = "截止时间未确认"
    else:
        return None

    if not missing:
        return None

    # 强制条件下不可安全默认的字段
    force_ask = {
        "topic",
        "scope",
        "purpose",
        "slideCountTarget",
        "sourcePolicy",
    }
    mandatory = assess_mandatory_conditions(brief, ctx)
    can_default = field not in force_ask and not mandatory
    if field in force_ask and any(
        r in mandatory
        for r in (
            "主题或交付目标无法唯一判断",
            "目标页数与内容范围明显不匹配",
            "需要时效数据但要求仅使用附件",
        )
    ):
        can_default = False

    score = float(impact)
    if field == "sourcePolicy" and _needs_timely_web_but_attachments_only(brief, ctx):
        score += 3
    return FieldScore(field=field, score=score, reason=reason, can_default=can_default)


def assess_clarification(brief: TaskBrief, ctx: ClarifyContext) -> ClarifyAssessment:
    mandatory = assess_mandatory_conditions(brief, ctx)
    conflict_penalty = 2.0 if mandatory and any("冲突" in r for r in mandatory) else 0.0
    high_risk = 3.0 if any("高风险" in r for r in mandatory) else 0.0

    field_scores: list[FieldScore] = []
    for field in FIELD_REWORK_IMPACT:
        fs = _field_missing_score(field, brief, ctx)
        if fs:
            field_scores.append(fs)

    field_scores.sort(key=lambda x: x.score, reverse=True)
    ask_fields = [f.field for f in field_scores if not f.can_default][:6]

    if mandatory and not ask_fields:
        ask_fields = [f.field for f in field_scores[: min(5, len(field_scores))]]

    must_ask = bool(mandatory) or bool(ask_fields)
    total = sum(f.score for f in field_scores) + conflict_penalty + high_risk

    if not must_ask and total < 3:
        ask_fields = []

    return ClarifyAssessment(
        must_ask=bool(ask_fields),
        mandatory_reasons=mandatory,
        field_scores=field_scores,
        ask_fields=ask_fields,
        conflict_penalty=conflict_penalty,
        high_risk_factor=high_risk,
    )


def build_requirement_summary(brief: TaskBrief) -> list[dict[str, Any]]:
    accepted = set(brief.defaults_accepted or [])
    sp = brief.source_policy
    source_label = "联网+附件" if sp.allow_web and sp.allow_uploads else (
        "仅附件" if sp.allow_uploads and not sp.allow_web else "仅联网"
    )
    if sp.require_citations:
        source_label += "（需引用）"

    items: list[tuple[str, str, Any]] = [
        ("topic", FIELD_LABELS["topic"], brief.topic),
        ("scope", FIELD_LABELS["scope"], brief.scope or brief.topic),
        ("purpose", FIELD_LABELS["purpose"], brief.purpose),
        ("audience", FIELD_LABELS["audience"], brief.audience),
        ("usageContext", FIELD_LABELS["usageContext"], brief.usage_context),
        ("slideCountTarget", FIELD_LABELS["slideCountTarget"], str(brief.slide_count_target)),
        ("language", FIELD_LABELS["language"], brief.language),
        ("tone", FIELD_LABELS["tone"], brief.tone),
        ("researchMode", FIELD_LABELS["researchMode"], brief.research_mode),
        ("sourcePolicy", FIELD_LABELS["sourcePolicy"], source_label),
        ("requireCitations", FIELD_LABELS["requireCitations"], "是" if sp.require_citations else "否"),
        ("narrativePreference", FIELD_LABELS["narrativePreference"], brief.narrative_preference),
        ("visualStyle", FIELD_LABELS["visualStyle"], brief.visual_style),
        (
            "brandConstraints",
            FIELD_LABELS["brandConstraints"],
            "、".join(brief.brand_constraints) if brief.brand_constraints else "无",
        ),
        ("aspectRatio", FIELD_LABELS["aspectRatio"], brief.aspect_ratio),
        (
            "chartRequirements",
            FIELD_LABELS["chartRequirements"],
            "、".join(brief.chart_requirements) if brief.chart_requirements else "无",
        ),
        ("speakerNotesRequired", FIELD_LABELS["speakerNotesRequired"], "需要" if brief.speaker_notes_required else "不需要"),
        ("exportTargets", FIELD_LABELS["exportTargets"], "、".join(brief.export_targets)),
        ("deadline", FIELD_LABELS["deadline"], brief.deadline or "未设置"),
    ]
    return [
        {
            "field": field,
            "label": label,
            "value": str(val) if val is not None else "",
            "isDefault": field in accepted,
        }
        for field, label, val in items
    ]
