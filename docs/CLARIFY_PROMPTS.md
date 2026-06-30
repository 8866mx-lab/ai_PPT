# 澄清阶段：思考过程 & 提示词修改指南

澄清 Guide Mode 由 **提示词**、**流式推送**、**前端展示** 三部分组成。你后续改文案/语气，主要动下面标 ★ 的文件。

## 文件一览

| 用途 | 文件路径 | 说明 |
|------|----------|------|
| ★ **思考过程 + 澄清问题 主提示词** | `backend/src/services/pipeline/prompts/clarification.py` | 改 `CLARIFY_COMBINED_SYSTEM`：trace 条数、语气、示例；改 `TRACE_PRELUDE_*`：LLM 返回前的首条占位文案 |
| 流式节奏（非提示词） | `backend/src/services/pipeline/clarify_trace_stream.py` | `TRACE_STREAM_INTERVAL_SEC`：每条 trace 间隔秒数；`EVENT_CLARIFY_TRACE` 事件类型 |
| 澄清业务编排 | `backend/src/services/pipeline/clarify.py` | 调用 LLM、解析 `traceEvents`、触发流式推送；一般不改提示词正文 |
| 规则兜底 trace（LLM 失败时） | `backend/src/workflow/clarify_display.py` → `build_trace_events()` | 固定三步中文模板 |
| SSE 事件定义 | `backend/src/workflow/events.py` | `EVENT_CLARIFY_TRACE = "clarify.trace"` |
| 前端流式消费 | `frontend/src/utils/clarifyTraceStream.ts` | 从 workflow 事件拼 trace |
| 前端状态 | `frontend/src/stores/useWorkspaceStore.ts` | `clarifyTraceStream` / `clarifyTraceElapsedMs` |
| ★ **思考过程 UI** | `frontend/src/components/ClarificationTraceList.tsx` + `.module.css` | 折叠、段落样式、耗时展示 |
| 澄清表单 UI | `frontend/src/components/ClarificationWizard.tsx` | 胶囊选项表单 |

## 数据流（方案 C）

```
用户发消息
  → ClarifyNode.generate_clarification_form()
      1. emit_trace_prelude()          # 立即 SSE：首条占位（规则文案）
      2. LLM(CLARIFY_COMBINED_SYSTEM)  # 返回 traceEvents + questions
      3. stream_clarify_trace_events() # 逐条 SSE：clarify.trace
      4. 写入 clarification artifact
  → 前端 SSE workflow 事件
      → useWorkspaceStore.clarifyTraceStream 更新
      → ClarificationTraceList 逐条展示
      → 表单就绪后自动收起思考块
```

## LLM 失败时

- 后端推送 `clarify.error` 事件，**不再**使用 `build_trace_events()` 固定三步文案
- 前端弹出 Toast：「系统异常，请重试」，界面保持当前状态


1. **必须保持 JSON 结构**：`traceEvents` + `questions` 同包返回（见 `CLARIFY_COMBINED_SYSTEM` 内示例）。
2. **trace 是给用户看的**：不要思维链、字段名、评分数值。
3. **条数**：建议 2–4 条；最后一条在需要用户确认时为 `active`。
4. **无 API Key / fallback 模式**：LLM 可能不返回 JSON，会退回 `build_trace_events()` 规则模板。

## 相关测试

- `backend/tests/test_clarify_display.py`
- `frontend/src/test/clarifyTraceStream.test.ts`
- `frontend/src/test/clarificationDisplay.test.ts`
