# 测试报告：T-010 Agent 状态机 + SSE 推送 + LLM/检索适配层功能闭环（T-010-fix 复验）

**测试时间**：2026-06-07  
**Tester Agent ID**：tester

## 结果：PASS

**降级验收标注**：LLM Key / SEARCH_API_KEY 未参与真实外部联调；后端 fallback / skip 逻辑与上轮一致。未宣称真实 LLM/博查联调通过。

## T-010-fix 复验焦点（上轮 FAIL 项）

| 检查项 | 结果 | 证据 |
|--------|------|------|
| 证据归纳卡片渲染 `evidence.sources` | PASS | `TaskStream.tsx:324-355`：`displaySources` 过滤 skip 哨兵后以 `sourceList` 列表渲染；有 `source_url` 时输出可点击链接 |
| SEARCH_API_KEY 缺失时显示「跳过联网检索」 | PASS | `isSearchSkippedSource`（`TaskStream.tsx:84-86`）匹配后端哨兵 `title=联网检索已跳过`；`searchSkipped` 为真时渲染 `<p className={styles.skipNotice}>跳过联网检索</p>`（`:329`） |
| 仅 skip 无摘要时卡片仍出现 | PASS | 卡片显示条件改为 `summary_points.length > 0 \|\| sources.length > 0`（`:324`），skip 哨兵单独在 `sources` 中即可触发卡片与提示 |

## 质量门禁

| 检查项 | 结果 | 证据 |
|--------|------|------|
| 前端 `npm run build` | PASS | `tsc --noEmit && vite build` 成功（7.40s） |
| `pytest backend/tests` | 未重跑 | 本机 Python 运行时不可用（WindowsApps stub，exit 9009）；上轮 35 passed；本轮变更为前端-only，Developer 声明未变 |
| 后端 skip 数据契约 | PASS（静态） | `agent_service.py:185-196` 写入 `title=联网检索已跳过`；`get_evidence_data`（`:589-612`）将哨兵保留在 `sources`；`test_evidence_with_data` 断言 `联网检索已跳过` ∈ source_titles |

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | Task Stream 阶段卡片依次出现，由真实 SSE 驱动 | PASS | 上轮已验；`AGENT_STAGES` + `handleStreamEvent` 未回退 |
| 2 | 顶栏步骤条随 SSE status 事件切换高亮 | PASS | 上轮已验；`WorkspacePage` → `TopBar` 链路未变 |
| 3 | 计划步骤卡片内容来自 GET /plan-steps | PASS | 上轮已验；`planStepService.ts` 真实 API 路径未变 |
| 4 | 证据归纳卡片显示检索摘要和来源；Key 缺失时显示「跳过联网检索」 | **PASS** | 上轮 FAIL 项已修复：摘要 `summary_points` + 来源 `displaySources` + skip 提示「跳过联网检索」均在 summarizing 卡片内渲染 |
| 5 | awaiting_outline_confirm 时大纲树与「确认大纲」可点击 | PASS | 上轮已验；`showConfirmBtn` 逻辑未变 |

## 与上轮 FAIL 对比

| 上轮问题 | 状态 |
|----------|------|
| 证据归纳卡片未渲染 `sources` | **已修复** — `displaySources.map` 渲染标题/链接/摘要 |
| Key 缺失时无「跳过联网检索」 | **已修复** — `skipNotice` 文案与后端哨兵检测对齐 |

## 超出范围发现（不影响当前任务判定）

| # | 问题 | 所属模块 | 建议处理方式 |
|---|------|---------|------------|
| 1 | 本机 Python 运行时不可用，pytest 未能复跑 | 环境 | Orchestrator/用户恢复 Python 3.11+ 后可做全量回归 |
