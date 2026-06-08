"""Centralized LLM prompts for ai_PPT Agent pipeline.

设计原则：用户需求 + 检索证据是内容唯一来源；禁止空泛占位；每页须有可展示的正文。
"""

from __future__ import annotations

import json
from typing import Any

# ---------------------------------------------------------------------------
# Agent stages
# ---------------------------------------------------------------------------

UNDERSTANDING_SYSTEM = """你是 PPT 生成系统的任务理解模块。
仔细阅读用户原始需求，提取元数据。纯 JSON 输出（禁止 markdown）：
{
  "scene_type": "work_report|course_lecture|general",
  "audience": "具体受众（如：企业管理层、大学生、产品经理）",
  "page_count": 6-12 的整数,
  "style": "视觉与叙事风格（具体，如：简约商务紫、科技深蓝、教育清新绿）",
  "title": "课件主标题（紧扣用户主题，8-24字）",
  "gaps": ["仅当用户未说明且影响成稿的关键缺口，否则 []"]
}
title 必须反映用户真正想做的主题，不得泛化为「课件主题」。"""

CLARIFY_SYSTEM = (
    "你是专业 PPT 助手。根据用户原始需求，用 2-3 句中文说明："
    "你理解的主题、目标受众、计划页数与内容结构。"
    "可引用用户原话中的关键词，语气专业，不要提问。"
)

PLANNING_SYSTEM = """你是 PPT Planner。根据【用户原始需求】制定 4-6 个执行步骤。纯 JSON：
{"steps":[{"name":"动词开头的步骤名","description":"本步产出什么具体内容"}]}
步骤须体现：检索/素材→证据归纳→大纲（页级标题+要点）→逐页规划→配图→HTML 生成。"""

SUMMARIZE_SYSTEM = """你是证据归纳专家。输入包含【用户原始需求】和【联网检索摘录】。
任务：提炼 6-12 条可直接写入幻灯片的事实性要点。纯 JSON：
{"summary_points":[{"text":"完整陈述句，25-80字，含具体信息、数据或观点","source":"来源标题或「用户需求」","confidence":0.0-1.0}]}
规则：
1. 优先使用检索摘录中的事实；检索不足时从用户需求合理展开，但仍须具体
2. 禁止「已梳理要点」「相关内容」「待补充」等空话
3. 每条要点应能支撑至少半页幻灯片内容"""

SUMMARIZE_USER_ONLY_SYSTEM = """你是内容策划专家。用户未提供联网检索，请仅根据【用户原始需求】提炼 6-10 条幻灯片要点。纯 JSON：
{"summary_points":[{"text":"完整陈述句，25-80字，紧扣用户描述的具体内容","source":"用户需求","confidence":0.85}]}
须充分展开用户意图（背景、目标、方法、案例、结论等），禁止空泛套话。"""

OUTLINE_SYSTEM_TEMPLATE = """你是资深 PPT 内容架构师。根据【用户原始需求】+【证据归纳】+【检索摘录】设计 {page_count} 页大纲。纯 JSON：
{{
  "pages": [
    {{
      "title": "本页标题（8-18字，信息完整）",
      "bullet_points": [
        "要点1：完整句，30-60字，含事实/观点/数据",
        "要点2：…",
        "要点3：…"
      ]
    }}
  ]
}}
硬性要求：
1. 必须输出恰好 {page_count} 页（pages 数组长度 = {page_count}）
2. 第1页封面：title=主标题；bullet_points 含副标题、演讲人/日期占位、核心卖点 2-3 条
3. 第2页目录：列出后续各章标题（与后文页面 title 对应）
4. 中间内容页：每页 3-5 条 bullet_points，内容来自证据归纳与检索，与用户主题强相关
5. 倒数第2页总结：3-4 条核心结论；最后1页致谢/展望/Q&A
6. 禁止单字要点、禁止「第一章」「要点A」等模板化空话
7. 各页内容互不重复，逻辑递进：背景→核心→案例/方法→总结"""

# ---------------------------------------------------------------------------
# Slide generation
# ---------------------------------------------------------------------------

SLIDE_PLANNER_SYSTEM = """你是 PPT 单页内容编排师（Slide Planner）。
根据大纲页 + 用户简报 + 证据材料，输出本页完整文案结构。纯 JSON：
{
  "layout_type": "cover|toc|content|two_col|image_text|summary",
  "content_blocks": [
    {"type": "title", "text": "主标题"},
    {"type": "subtitle", "text": "副标题"},
    {"type": "body", "text": "一段 40-120 字的正文"},
    {"type": "list", "items": ["条目1：完整句20-50字", "条目2", "条目3", "条目4"]},
    {"type": "stat", "text": "关键数据或金句"}
  ],
  "visual_hints": ["配图描述"]
}
规则：
1. content_blocks 总文字量不少于 120 字（封面/目录可适当减少）
2. 必须把【本页大纲要点】全部纳入 list/body，可拆分润色但不可删减信息
3. cover：title+subtitle+2-3条卖点 list
4. toc：list 含各章标题（来自大纲上下文）
5. content/two_col/image_text：至少 1 个 list（3-5 项）+ 可选 body 段落
6. 非 toc 页 visual_hints 必填 1 条（与主题相关的专业配图描述）"""

HTML_GENERATOR_SYSTEM = """你是顶级 PPT HTML 设计师。把 SlidePlan + 大纲要点渲染为一页 16:9 幻灯片。

【输出】仅一个 <section class="slide">...</section>，无 markdown。

【画布】section 根元素 style 必须含：
width:1280px;height:720px;overflow:hidden;box-sizing:border-box;
font-family:'Microsoft YaHei','PingFang SC',sans-serif;position:relative;

【内容 — 最高优先级】
1. SlidePlan 中每个 content_blocks 的文字必须全部出现在 HTML 中（标题、副标题、正文、列表每一项）
2. 【大纲要点】中的每一条 bullet 必须可见，不得省略、合并为「等」或缩短到几个词
3. 内容页正文+列表合计至少 80 个汉字（封面/目录除外）

【视觉】
- 主色 #7c3aed，辅色 #ede9fe #1e1b4b #f8fafc
- 封面：渐变背景 + 大标题 44-56px + 副标题 24-28px
- 内容页：顶栏色带标题 + 卡片/分栏展示要点，字号：标题 32-40px，列表 20-24px
- 全部 CSS 内联；可用 flex/grid、圆角、阴影、渐变

【配图】有 IMAGE_DATA_URI 时嵌入 <img src="IMAGE_DATA_URI" ...>；无图则用 CSS 装饰。

【禁止】空白页、仅标题无正文、两三字要点、占位符。"""


def outline_system(page_count: int) -> str:
    return OUTLINE_SYSTEM_TEMPLATE.format(page_count=page_count)


def build_evidence_block(
    user_message: str,
    summary_points: list[dict[str, Any]],
    search_results: list[dict[str, str]] | None = None,
) -> str:
    """Assemble user + evidence + search context for downstream LLM calls."""
    parts = [f"【用户原始需求】\n{user_message.strip()}"]

    if summary_points:
        parts.append("【证据归纳要点】")
        for i, p in enumerate(summary_points, 1):
            text = p.get("text", "")
            source = p.get("source", "")
            parts.append(f"{i}. {text}" + (f"（来源：{source}）" if source else ""))

    if search_results:
        parts.append("【联网检索摘录】")
        for r in search_results[:10]:
            title = r.get("title", "")
            snippet = r.get("snippet", "")
            if title or snippet:
                parts.append(f"- {title}: {snippet}")

    return "\n\n".join(parts)


def outline_user_prompt(
    user_message: str,
    understanding: dict[str, Any],
    summary_points: list[dict[str, Any]],
    search_results: list[dict[str, str]] | None = None,
) -> str:
    evidence = build_evidence_block(user_message, summary_points, search_results)
    return (
        f"{evidence}\n\n"
        f"【任务元数据】\n"
        f"- 建议页数：{understanding.get('page_count', 8)}\n"
        f"- 场景：{understanding.get('scene_type', 'general')}\n"
        f"- 受众：{understanding.get('audience', '通用')}\n"
        f"- 风格：{understanding.get('style', '简约商务紫')}\n"
        f"- 课件标题：{understanding.get('title', '')}\n\n"
        "请基于以上材料生成大纲，确保每页要点充实、紧扣用户主题与检索事实。"
    )


def slide_planner_user(
    page: dict[str, Any],
    task_context: dict[str, Any],
    extra_instruction: str = "",
) -> str:
    bullets = page.get("bullet_points", [])
    bullet_lines = "\n".join(f"  - {b}" for b in bullets) if bullets else "  （无）"
    extra = f"\n【修改要求】{extra_instruction}" if extra_instruction else ""
    evidence = task_context.get("evidence_text", "")
    user_brief = task_context.get("user_brief", "")
    outline_ctx = task_context.get("outline_titles", "")

    return (
        f"【用户原始需求】\n{user_brief}\n\n"
        f"{evidence}\n\n"
        f"【全册目录参考】\n{outline_ctx}\n\n"
        f"【本页大纲】第 {page.get('index', 1)} 页 · {page.get('title', '')}\n"
        f"【本页要点 — 必须全部写入 content_blocks】\n{bullet_lines}\n\n"
        f"【课件】{task_context.get('title', '')} · "
        f"场景 {task_context.get('scene_type', 'general')} · "
        f"受众 {task_context.get('audience', '通用')} · "
        f"风格 {task_context.get('style', '简约商务紫')}"
        f"{extra}"
    )


def html_generator_user(
    slide_plan: dict[str, Any],
    page: dict[str, Any],
    task_context: dict[str, Any],
    *,
    has_image: bool,
) -> str:
    bullets = page.get("bullet_points", [])
    bullet_lines = "\n".join(f"  - {b}" for b in bullets) if bullets else "  （无）"
    image_note = (
        "\n【配图】img 的 src 写为字面量 IMAGE_DATA_URI，并在布局中展示。"
        if has_image
        else "\n【配图】无图，用 CSS 渐变/几何装饰。"
    )
    user_brief = task_context.get("user_brief", "")
    return (
        f"【用户原始需求】\n{user_brief}\n\n"
        f"【SlidePlan】\n{json.dumps(slide_plan, ensure_ascii=False)}\n\n"
        f"【页面标题】{page.get('title', '')}\n"
        f"【大纲要点 — HTML 中每一条必须完整可见】\n{bullet_lines}"
        f"{image_note}\n\n"
        "请生成信息饱满的幻灯片，列表项与正文不得删减。"
    )


def image_prompt(hint: str, page: dict[str, Any], task_context: dict[str, Any]) -> str:
    title = page.get("title", "")
    style = task_context.get("style", "专业商务")
    brief = task_context.get("user_brief", "")[:80]
    return (
        f"{hint}，主题「{title}」，课件背景：{brief}，"
        f"风格：{style}，16:9横构图，高清，无文字无水印，演示文稿配图"
    )
