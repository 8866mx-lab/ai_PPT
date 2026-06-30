"""Preset card-style options for clarification questions."""

from __future__ import annotations

from typing import Any

OPTION_CARD = dict[str, Any]


def _cards(items: list[tuple[str, str, str, Any]]) -> list[OPTION_CARD]:
    return [
        {"optionId": oid, "label": label, "description": desc, "value": value}
        for oid, label, desc, value in items
    ]


VISUAL_STYLE_CARDS = _cards(
    [
        (
            "A",
            "麦肯锡咨询风",
            "经典模板、黑灰配色、专业克制",
            "麦肯锡咨询风",
        ),
        (
            "B",
            "硅谷科技风",
            "深色/高对比、大胆线条、富有感染力",
            "硅谷科技风",
        ),
        (
            "C",
            "现代简约数据风",
            "多维图表、卡片式布局、高密度信息",
            "现代简约数据风",
        ),
        ("D", "其他", "自定义描述你的风格偏好", "其他"),
    ]
)

NARRATIVE_CARDS = _cards(
    [
        ("A", "逻辑递进", "背景→问题→方案→结论", "逻辑递进"),
        ("B", "故事叙事", "以案例/故事串联观点", "故事叙事"),
        ("C", "对比论证", "现状 vs 目标 / 方案对比", "对比论证"),
        ("D", "清单要点", "分模块罗列关键信息", "清单要点"),
    ]
)

AUDIENCE_CARDS = _cards(
    [
        ("A", "高管决策层", "强调结论与 ROI", "高管决策层"),
        ("B", "业务同事", "强调可执行与协作", "业务同事"),
        ("C", "学生/学员", "强调概念与练习", "学生/学员"),
        ("D", "外部客户", "强调价值与信任", "外部客户"),
    ]
)

RESEARCH_DEPTH_CARDS = _cards(
    [
        ("A", "轻量检索", "仅补充关键事实", "skip"),
        ("B", "标准研究", "多源交叉验证", "auto"),
        ("C", "深度研究", "广泛检索+引用", "required"),
        ("D", "仅用附件", "不联网，只用上传材料", "skip"),
    ]
)

SOURCE_POLICY_CARDS = _cards(
    [
        ("A", "联网+附件", "允许检索并引用上传文件", {"allowWeb": True, "allowUploads": True}),
        ("B", "仅附件", "不联网，只用用户材料", {"allowWeb": False, "allowUploads": True}),
        ("C", "仅联网", "不依赖附件", {"allowWeb": True, "allowUploads": False}),
        ("D", "需标注引用", "所有数据需附来源", {"requireCitations": True}),
    ]
)

TONE_CARDS = _cards(
    [
        ("A", "专业克制", "客观、严谨、少修辞", "专业克制"),
        ("B", "亲和易懂", "口语化、面向非专业听众", "亲和易懂"),
        ("C", "激励鼓舞", "积极向上、富有感染力", "激励鼓舞"),
        ("D", "学术严谨", "术语规范、论证完整", "学术严谨"),
    ]
)

PAGE_COUNT_CARDS = _cards(
    [
        ("A", "精简 6 页", "核心观点快速传达", 6),
        ("B", "标准 8-10 页", "平衡深度与节奏", 8),
        ("C", "完整 12-15 页", "充分展开论证", 12),
        ("D", "其他", "自定义页数", "custom"),
    ]
)

FIELD_CARD_TEMPLATES: dict[str, list[OPTION_CARD]] = {
    "visualStyle": VISUAL_STYLE_CARDS,
    "narrativePreference": NARRATIVE_CARDS,
    "audience": AUDIENCE_CARDS,
    "researchMode": RESEARCH_DEPTH_CARDS,
    "sourcePolicy": SOURCE_POLICY_CARDS,
    "tone": TONE_CARDS,
    "slideCountTarget": PAGE_COUNT_CARDS,
}

FIELD_GROUP_TITLES: dict[str, str] = {
    "visualStyle": "视觉版式与风格倾向",
    "narrativePreference": "叙事结构偏好",
    "audience": "目标受众",
    "researchMode": "研究深度",
    "sourcePolicy": "资料来源策略",
    "tone": "语气风格",
    "slideCountTarget": "页数与范围",
    "topic": "主题与范围",
    "purpose": "交付目标",
    "scope": "内容范围",
}


def build_question_from_field(field: str, *, reason: str = "") -> dict[str, Any]:
    cards = FIELD_CARD_TEMPLATES.get(field)
    group = FIELD_GROUP_TITLES.get(field, FIELD_GROUP_TITLES.get(field, "需求确认"))
    if cards:
        return {
            "questionId": f"q_{field}",
            "field": field,
            "question": group,
            "groupTitle": group,
            "type": "card_choice",
            "optionCards": cards,
            "reason": reason,
            "required": field in {"topic", "purpose", "slideCountTarget", "sourcePolicy"},
            "skippable": field not in {"topic", "purpose"},
        }
    return {
        "questionId": f"q_{field}",
        "field": field,
        "question": f"请补充{FIELD_GROUP_TITLES.get(field, field)}",
        "groupTitle": FIELD_GROUP_TITLES.get(field, field),
        "type": "text",
        "optionCards": [],
        "reason": reason,
        "required": True,
        "skippable": True,
    }
