# C→P→E→V 提示词修改指南

工作流采用 **Coordinator → Planner → Executor → Verifier** 四段式 Agent。改提示词时按角色找对应文件，**改完须重启后端**（`.\scripts\dev\restart-backend.ps1`）。

## 一览表

| 角色 | 阶段 | 主要提示词文件 | 常量 / 函数名 |
|------|------|----------------|---------------|
| **C** Coordinator | 需求理解、澄清 | `pipeline/prompts/clarification.py` | `CLARIFY_COMBINED_SYSTEM`、`TRACE_PRELUDE_*` |
| **C** Coordinator | 简报解析 | `services/prompts.py` | `UNDERSTANDING_SYSTEM` |
| **C** Coordinator | 澄清旁白（旧） | `services/prompts.py` | `CLARIFY_SYSTEM` |
| **P** Planner | 检索/执行计划 | `services/prompts.py` | `PLANNING_SYSTEM` |
| **E** Executor | 证据归纳 | `services/prompts.py` | `SUMMARIZE_SYSTEM`、`SUMMARIZE_USER_ONLY_SYSTEM` |
| **E** Executor | 大纲生成 | `services/prompts.py` | `OUTLINE_SYSTEM_TEMPLATE` / `outline_system()` |
| **E** Executor | 主题设计 | `pipeline/theme.py` | `THEME_SYSTEM` |
| **E** Executor | 单页内容规划 | `services/prompts.py` | `SLIDE_PLANNER_SYSTEM` |
| **E** Executor | HTML 幻灯片 | `services/prompts.py` | `HTML_GENERATOR_SYSTEM` |
| **E** Executor | 配图描述 | `services/prompts.py` | `image_prompt()` |
| **V** Verifier | 规则校验 | `workflow/graph/verifier.py` | 无 LLM，改验收规则即可 |

## 按文件说明

### `clarification.py`（澄清阶段 ★ 最常改）

- 思考过程 trace + 澄清问题 JSON 结构
- 详见项目根 `docs/CLARIFY_PROMPTS.md`

### `services/prompts.py`（核心 LLM 提示词 ★）

集中维护理解、规划、归纳、大纲、幻灯片等 **E/P 段** 的 system prompt 与用户 prompt 拼装函数：

- `build_evidence_block()`、`outline_user_prompt()`、`slide_planner_user()`、`html_generator_user()`

### `pipeline/theme.py`

主题色板、字体、样页风格：`THEME_SYSTEM`

### `workflow/graph/nodes.py`

**不是提示词**，但含 Planner/Executor **固定旁白文案**（如「需求已对齐，正在规划…」）。要改气泡文字在这里搜 `emit_agent_narration`。

### `workflow/graph/verifier.py`

**V 段** 纯规则：证据条数、大纲页数、幻灯片 HTML 长度等，无 LLM 调用。

## 调用链（便于定位）

```
用户发消息
  → C: ParseBriefNode + ClarifyNode（clarification.py / UNDERSTANDING_SYSTEM）
  → 用户确认澄清
  → LangGraph: coordinator → planner → executor_research → verifier_research
       planner: PLANNING_SYSTEM
       research: SUMMARIZE_* 
  → 大纲门禁
  → executor_outline: OUTLINE_SYSTEM
  → 主题门禁
  → executor_theme: THEME_SYSTEM
  → 确认主题后
  → executor_slides: SLIDE_PLANNER + HTML_GENERATOR
  → verifier_slides: verifier.py 规则
```

## 注意

1. 澄清 JSON 必须保留 `traceEvents` + `questions` 结构（见 `CLARIFY_COMBINED_SYSTEM` 示例）。
2. 大纲/幻灯片 prompt 中的 `{page_count}` 等占位符勿删。
3. Mock / 无 API Key 时会走降级模板，与 prompt 无关。
