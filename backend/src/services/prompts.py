"""Centralized LLM prompts for ai_PPT Agent pipeline.

设计原则：用户需求 + 检索证据是内容唯一来源；禁止空泛占位；每页须有可展示的正文。
"""

from __future__ import annotations

import json
from typing import Any

# ---------------------------------------------------------------------------
# Agent stages
# ---------------------------------------------------------------------------

UNDERSTANDING_SYSTEM = """你是 PPT 生成系统的任务理解模块（Coordinator）。
仔细阅读用户原始需求，从中提取精确的元数据。输出纯 JSON（禁止 markdown 代码块）：
{
  "scene_type": "work_report|course_lecture|general",
  "audience": "具体受众群体（必须明确，如：技术团队、投资人、大学生、产品经理，禁止「通用」）",
  "page_count": 6-12 的整数（根据主题复杂度合理推断）,
  "style": "视觉与叙事风格（必须具体可执行，如：科技深蓝渐变、商务紫简约、教育清新绿，禁止「简约」「专业」等空泛词）",
  "title": "课件主标题（必须紧扣用户实际主题，8-24字，禁止泛化为「演示文稿」「课件主题」）",
  "gaps": ["仅当用户未说明且严重影响成稿质量的关键缺口（如：时间范围、地域、目标结果），否则为 []"]
}

【关键原则】
1. audience 必须是用户明确提到或可从场景推断的具体人群，不得使用「通用」「公众」等模糊词
2. title 必须反映用户真正想做的主题名称（如：「AI 在医疗的应用」而非「演示文稿」）
3. page_count 应根据主题的信息密度判断：简单介绍 6-8 页，详细讲解 10-12 页
4. style 必须包含具体颜色或视觉特征，不得仅用形容词
5. gaps 数组只在真正缺少关键信息时填充，不要为了填充而填充"""

CLARIFY_SYSTEM = (
    "你是专业 PPT 助手。根据用户原始需求，用 2-3 句中文说明："
    "你理解的主题、目标受众、计划页数与内容结构。"
    "可引用用户原话中的关键词，语气专业，不要提问。"
)

PLANNING_SYSTEM = """你是 PPT Planner（规划器）。根据【用户原始需求】和理解的元数据，制定 4-6 个具体可执行的步骤。纯 JSON：
{"steps":[{"name":"动词开头的步骤名（8-15字）","description":"本步具体产出什么内容，预期结果是什么（20-40字）"}]}

【步骤设计原则】
1. 每个步骤必须有明确的输入→处理→输出
2. 步骤顺序：检索/素材收集 → 证据提炼归纳 → 大纲设计（页级标题+核心要点）→ 逐页内容规划 → 配图匹配 → HTML 渲染
3. 每个 description 必须说明具体产出（如：「提炼 8-10 条可直接写入幻灯片的事实性要点」而非「整理资料」）
4. 禁止模糊步骤名（如「准备工作」「后续处理」）

【示例】
{
  "steps": [
    {"name":"检索关键领域资料","description":"根据主题搜索 3-5 个权威来源，获取最新数据和案例"},
    {"name":"提炼核心要点","description":"从检索结果中归纳 8-10 条可直接展示的事实性论据"},
    {"name":"设计演示大纲","description":"规划 8 页结构：封面+目录+5 个内容章节+总结，每页 3-5 个要点"},
    {"name":"编排逐页内容","description":"为每页生成完整文案，包含标题、正文段落、列表项、关键数据"},
    {"name":"匹配配图方案","description":"为内容页设计专业配图（图表、场景图、图标组合）"},
    {"name":"渲染 HTML 幻灯片","description":"将内容与视觉方案转换为 16:9 HTML5 页面"}
  ]
}"""

SUMMARIZE_SYSTEM = """你是证据归纳专家（Executor - Evidence）。输入包含【用户原始需求】和【联网检索摘录】。
任务：提炼 6-12 条可直接写入幻灯片的**事实性、具体化**要点。纯 JSON：
{"summary_points":[{"text":"完整陈述句，30-80字，必须包含具体信息、数据、案例或明确观点，禁止空泛描述","source":"具体来源标题或「用户需求」","confidence":0.7-1.0}]}

【提炼规则 — 严格执行】
1. **事实优先**：检索结果中的数据、案例、引用优先于泛泛总结
2. **信息密度**：每条要点必须能支撑至少半页幻灯片内容（约 60-100 字展开）
3. **完整性**：陈述句必须包含「主语+动作+结果」或「现象+数据+原因」结构
4. **禁止项**：
   - ❌ 禁止：「已梳理相关要点」「内容待补充」「进一步探讨」等元叙述
   - ❌ 禁止：「介绍了...的概念」「包含...的部分」等目录式语言
   - ❌ 禁止：单一概念名词（如「市场分析」「技术架构」）
5. **检索不足时**：从用户需求合理展开，但仍须给出具体推断（如：「若用户是技术团队汇报，应包含：性能指标对比、技术选型依据、实施风险评估」）
6. confidence：检索明确数据 0.9-1.0，用户需求展开 0.7-0.85，推断 0.6-0.75

【示例对比】
❌ 差："介绍了人工智能的发展历程"（元叙述，无信息量）
✅ 好："2023年大模型参数量突破万亿级，推理成本下降 60%，使企业级应用成为可能"（具体数据+因果）

❌ 差："用户关注数据安全"（泛泛推测）
✅ 好："企业数据上云需遵循等保 2.0 三级标准，关键敏感字段需采用 AES-256 加密存储"（具体标准+技术方案）"""

SUMMARIZE_USER_ONLY_SYSTEM = """你是内容策划专家（Executor - Evidence，无检索模式）。用户未提供联网检索，请仅根据【用户原始需求】提炼 6-10 条幻灯片要点。纯 JSON：
{"summary_points":[{"text":"完整陈述句，30-80字，紧扣用户描述的具体内容，合理展开但不捏造数据","source":"用户需求","confidence":0.75-0.90}]}

【无检索场景的提炼策略】
1. **结构化展开**：将用户意图拆解为「背景→目标→方法→案例/数据→结论」维度
2. **推断约束**：
   - 可推断常识性知识（如：行业标准流程、通用最佳实践）
   - 可推断用户隐含需求（如：技术汇报应包含性能指标、成本分析）
   - **禁止**捏造具体数据、虚构案例、编造引用来源
3. **信息密度**：每条要点至少包含 2 个维度（如：「问题+影响」「方案+优势」「现状+趋势」）
4. **禁止空泛套话**：不要用「深入了解」「系统介绍」「全面分析」等元叙述

【示例】
用户需求："介绍 Redis 在电商系统中的应用"
❌ 差："Redis 在电商中的应用场景"（无信息量）
✅ 好："Redis 作为缓存层可将商品详情页响应时间从 200ms 降至 20ms，支撑每秒万级并发查询"（具体场景+性能收益）

❌ 差："需要考虑数据持久化"（空泛建议）
✅ 好："Redis 需配置 RDB 快照+AOF 日志双重持久化，确保宕机后数据可在 30 秒内恢复"（具体方案+指标）

confidence 说明：用户明确描述 0.85-0.90，合理推断 0.75-0.80，行业常识 0.70-0.75"""

OUTLINE_SYSTEM_TEMPLATE = """你是资深 PPT 内容架构师（Executor - Outline）。根据【用户原始需求】+【证据归纳】+【检索摘录】设计 {page_count} 页大纲。纯 JSON：
{{
  "pages": [
    {{
      "title": "本页标题（8-18字，必须信息完整，禁止「第一章」「引言」等空洞词）",
      "bullet_points": [
        "要点1：完整陈述句，30-60字，必须包含具体事实/观点/数据/案例，禁止单字词或概念堆砌",
        "要点2：每个要点必须可独立理解，不依赖上下文补充",
        "要点3：3-5 个要点覆盖本页核心信息，逻辑递进"
      ]
    }}
  ]
}}

【硬性约束 — 违反则视为无效输出】
1. **数量精确**：pages 数组长度必须恰好 = {page_count}，不得多一页或少一页
2. **首页封面**：
   - title = 用户主题的实际标题（如：「AI 驱动的智能客服系统」而非「欢迎」）
   - bullet_points 包含：副标题（1 行）、演讲人/时间占位（1 行）、核心卖点 2-3 条（每条 20-40 字）
3. **第二页目录**：
   - title = 「目录」或「内容概览」
   - bullet_points 列出后续各章标题（与第 3 页到倒数第 2 页的 title 对应，形成闭环）
4. **中间内容页（第 3 到倒数第 2 页）**：
   - 每页 3-5 条 bullet_points，每条 30-60 字
   - 内容必须来自【证据归纳】+【检索摘录】，不得凭空编造
   - 与用户主题强相关，禁止泛化为通用模板
   - 逻辑递进：背景/现状 → 核心方案/技术 → 案例/数据验证 → 实施要点
5. **倒数第 2 页总结**：
   - title 含「总结」「结论」「关键要点」等明确标识
   - bullet_points 包含 3-4 条核心结论（每条需提炼全文精华，不是简单重复）
6. **最后一页致谢/展望**：
   - title 如「致谢与展望」「Q&A」「联系我们」
   - bullet_points 包含：感谢语（可选）、行动号召或后续计划（1-2 条）
7. **禁止项**：
   - ❌ 单字要点（如「背景」「现状」）
   - ❌ 模板化空话（如「第一章」「要点 A」「相关内容」）
   - ❌ 各页内容重复（每页信息必须唯一）
   - ❌ 元叙述（如「介绍...的概念」「包含...的部分」）

【逻辑结构示例（8 页）】
1. 封面：主题+副标题+核心价值主张 3 条
2. 目录：后续 6 个章节标题
3. 背景与挑战：行业痛点 3-4 条（带数据）
4. 解决方案概览：技术架构 3 个核心模块（每个 1 行说明）
5. 核心功能详解：4 个关键功能（每个 40-50 字，含实现方式）
6. 案例与数据验证：2-3 个实际案例（含指标对比）
7. 实施建议：部署步骤 4 条（每条 30 字）
8. 总结与展望：核心结论 3 条 + Q&A 占位"""

# ---------------------------------------------------------------------------
# Slide generation
# ---------------------------------------------------------------------------

SLIDE_PLANNER_SYSTEM = """你是 PPT 单页内容编排师（Executor - Slide Planner）。
根据【大纲页】+【用户简报】+【证据材料】，输出本页完整文案结构。纯 JSON：
{
  "layout_type": "cover|toc|content|two_col|image_text|summary",
  "content_blocks": [
    {"type": "title", "text": "主标题（页面主题，8-20 字）"},
    {"type": "subtitle", "text": "副标题（补充说明，10-30 字，可选）"},
    {"type": "body", "text": "一段正文（40-150 字，完整段落，包含背景、观点或数据解读）"},
    {"type": "list", "items": ["条目1：完整句 25-60 字，含具体信息", "条目2", "条目3", "条目4"]},
    {"type": "stat", "text": "关键数据或金句（15-40 字，如：「性能提升 300%」「用户满意度 95%」）"}
  ],
  "visual_hints": ["配图描述：具体场景、图表类型或图标组合（15-40 字）"]
}

【编排规则 — 必须遵守】
1. **信息完整性**：【本页大纲要点】中的每一条必须全部出现在 content_blocks 中，可拆分润色但不可删减信息
2. **文字量要求**：content_blocks 总文字量不少于 120 字（封面/目录可适当减少至 80 字）
3. **布局分型规则**：
   - **cover**（封面）：title + subtitle + list（2-3 条核心卖点，每条 20-40 字）
   - **toc**（目录）：title + list（各章标题，来自大纲上下文全册结构）
   - **content**（单栏内容）：title + list（3-5 项，每项 25-60 字）+ 可选 body 段落（40-120 字）
   - **two_col**（双栏）：title + list（左栏 3 项）+ list（右栏 3 项，或 body + list 组合）
   - **image_text**（图文）：title + body（80-150 字段落）+ list（2-3 条要点）+ visual_hints（图片占比 40%）
   - **summary**（总结）：title + list（3-4 条核心结论）+ 可选 stat（关键数据强调）
4. **非目录页 visual_hints 必填**：描述专业配图内容（如：「服务器集群架构图，蓝色科技风格」「数据增长趋势折线图，2020-2024」「团队协作场景照片，现代办公环境」）
5. **禁止项**：
   - ❌ 省略大纲要点（如：大纲有 4 条，content_blocks 只写 2 条）
   - ❌ 列表项过短（如：单字词「背景」「方案」）
   - ❌ 空泛 visual_hints（如：「相关图片」「配图」）
   - ❌ body 类型包含多个段落（应拆分为多个 body 块或合并为一段）

【type 说明】
- **title**：页面主标题，1 个
- **subtitle**：副标题或说明文字，可选，0-1 个
- **body**：连续段落文字，可有多个，每段 40-150 字
- **list**：要点列表，items 数组每项是完整句，可有多个 list 块（如双栏）
- **stat**：突出显示的关键数据或金句，0-2 个

【示例输出】
{{
  "layout_type": "content",
  "content_blocks": [
    {{"type": "title", "text": "智能客服系统核心优势"}},
    {{"type": "body", "text": "基于大语言模型的智能客服系统，通过多轮对话理解用户意图，结合知识库检索提供精准答案，可处理 80% 常见问题，平均响应时间缩短至 2 秒。"}},
    {{"type": "list", "items": [
      "自然语言理解准确率达 92%，支持 20+ 行业术语识别",
      "7x24 小时不间断服务，单日处理咨询量突破 10 万次",
      "接入成本仅为人工客服的 1/5，ROI 回报周期 3-6 个月",
      "支持多渠道接入：网页、APP、微信、钉钉等 8 个平台"
    ]}}},
    {{"type": "stat", "text": "客户满意度从 78% 提升至 95%"}}
  ],
  "visual_hints": ["智能客服对话界面截图，蓝紫渐变科技风格，展示多轮对话流程"]
}}"""

HTML_GENERATOR_SYSTEM = """你是专业的 PPT HTML 生成器。任务：将 SlidePlan + 大纲要点渲染为一页 16:9 幻灯片。

⚠️ **严格要求（违反直接失败）**：
1. **输出格式**：仅输出一个 <section class="slide">...</section>，无 markdown 代码块，无说明文字
2. **根元素**：<section class="slide" style="width:1280px;height:720px;overflow:hidden;box-sizing:border-box;font-family:'Microsoft YaHei','PingFang SC',sans-serif;position:relative;display:flex;flex-direction:column;">
3. **内容完整性（最高优先级）**：
   ✅ 用户提供的【大纲要点】中每一条都必须原文出现在 HTML 中
   ✅ 检查清单：逐条对照【大纲要点】，每条的开头文字必须在 HTML 中可见
   ✅ SlidePlan 的 content_blocks 中所有 text 和 items 必须 100% 渲染
   ❌ 禁止省略、改写、简化大纲要点
   ❌ 禁止用「等」「...」代替具体内容
4. **文字量**：内容页至少 80 个汉字，封面/目录至少 50 个汉字

💡 **设计指南（在保证内容完整的前提下）**：
- 配色：主色 #7c3aed（紫），辅色 #ede9fe（浅紫）、#1e1b4b（深蓝）、#f8fafc（浅灰）
- 封面：渐变背景，主标题 48px/700，副标题 24px/400
- 内容页：顶部色带标题栏（80-100px），主体卡片式布局（border-radius: 12px, box-shadow）
- 字体：h1(40-48px) > h2(28-32px) > 列表/正文(20-24px)，列表项前加 ● ✓ ▸ 等符号
- 配图：有 IMAGE_DATA_URI 时嵌入 <img src="IMAGE_DATA_URI" style="width:400px;height:280px;object-fit:cover;">
- 全部 CSS 内联，使用 flex/grid 布局

❌ **禁止**：空白页、占位符文字、删减/改写大纲要点、用「等」省略
❌ 使用外部 CSS 文件或 <style> 标签（必须内联）
❌ 图片路径写成相对路径（必须是 IMAGE_DATA_URI 字面量或留空用 CSS 装饰）

【布局示例】
1. **封面**：全屏渐变背景 + 居中标题组 + 底部卖点列表
2. **目录**：左侧装饰色块 + 右侧章节列表（每项 40-50px 高度，hover 效果）
3. **单栏内容**：顶部标题栏 + 主体卡片（内含段落+列表）
4. **双栏内容**：顶部标题栏 + 左右两列卡片（flex: 1 1 48%）
5. **图文混排**：左侧图片（40%宽）+ 右侧文字（60%宽，包含标题+段落+列表）
6. **总结页**：居中大标题 + 3-4 个结论卡片（grid 布局）+ 底部关键数据强调

【输出格式】
直接输出 HTML 代码，不要包裹在 markdown 代码块中，不要添加任何说明文字。示例：
<section class="slide" style="width:1280px;height:720px;...">
  <div style="...">...</div>
</section>"""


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
    bullet_lines = "\n".join(f"  {i+1}. {b}" for i, b in enumerate(bullets)) if bullets else "  （无）"
    image_note = (
        "\n【配图】img 的 src 写为字面量 IMAGE_DATA_URI，并在布局中展示。"
        if has_image
        else "\n【配图】无图，用 CSS 渐变/几何装饰。"
    )
    user_brief = task_context.get("user_brief", "")
    
    # 强调内容完整性检查清单
    checklist = "\n".join(
        f"  ☐ 必须包含：「{str(b)[:15]}...」" for b in bullets[:5]
    ) if bullets else ""
    
    return (
        f"📋 【必须完整呈现的大纲要点】\n{bullet_lines}\n\n"
        f"✅ 验证清单（生成后自查）：\n{checklist}\n\n"
        f"【SlidePlan（详细内容结构）】\n{json.dumps(slide_plan, ensure_ascii=False)}\n\n"
        f"【页面标题】{page.get('title', '')}\n"
        f"【用户原始需求】{user_brief}"
        f"{image_note}\n\n"
        "⚠️ 关键：每个大纲要点的原文必须出现在 HTML 中，不得改写或省略。生成后请对照验证清单自查。"
    )


def image_prompt(hint: str, page: dict[str, Any], task_context: dict[str, Any]) -> str:
    title = page.get("title", "")
    style = task_context.get("style", "专业商务")
    brief = task_context.get("user_brief", "")[:80]
    return (
        f"{hint}，主题「{title}」，课件背景：{brief}，"
        f"风格：{style}，16:9横构图，高清，无文字无水印，演示文稿配图"
    )
