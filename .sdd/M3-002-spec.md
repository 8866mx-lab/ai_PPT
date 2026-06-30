# M3-002 — 大纲 Executor 事件收敛 + 前端废弃 stage.* UI 隐藏

> 生成日期：2026-06-27  
> 阶段：C→P→E→V 迁移 M3（第二步）  
> 前置：**M3-001 PASS**

---

## 1. 基本信息

| 字段 | 值 |
|------|----|
| **id** | M3-002 |
| **title** | `agent.presentation` 从 Executor 收敛 + Timeline 废弃旧 stage.* / 阶段卡片墙 UI 隐藏 |
| **type** | integration |
| **依赖** | M3-001 |
| **feature flag** | `USE_LANGGRAPH=true` 时后端 presentation 收敛生效；前端改动对双路径均生效 |
| **user_gate** | `true`（用户从中栏 Timeline 可见验收） |

---

## 2. 描述

### 后端（Executor 大纲步）

- `OutlineNode` / `outline.py` 当前通过 `emit_agent_plan_step` 更新计划步，**未**统一 emit `agent.presentation`（ARCHITECTURE §5.7、PRD 场景 D）。
- M3-001 完成后，在 LangGraph 路径增加 **`executor_outline_node`**（或扩展现有 executor 环的条件路由），在大纲生成完成时 emit：
  - `agent.presentation`（`action=outline_ready`, `detail` 为用户可见文案）
  - `agent.plan.step` 第三步 completed
  - （可选）`agent.narration role=executor` 完成说明
- `USE_LANGGRAPH=false` 时 `OutlineNode` 行为不变；可在 orchestrator 路径补发同等 `agent.presentation` 以保持 Timeline 一致（不得双发）。

### 前端（ARCHITECTURE §5.2 / PRD §3.2.2）

废弃并隐藏：

- 旧 Agent 阶段卡片墙（`AGENT_STAGE_CARDS` / `getAgentCardState` 渲染路径，若仍存在）
- `BriefSummaryGuide` 长字段表（澄清期改用 `ClarificationHistory` + Timeline）
- `agentTimelineAdapter` 在 **已有 `agent.*` 事件** 时仍合成的 `legacyItemsFromEvents` / `legacySupplementaryItems` 中 `stage.progress` / `stage.started` narration
- `streamMessage` 对 gate-only 内部 label 的兜底 promotion（保持并加固单测）

保留：用户气泡、澄清卡/历史、`AgentTimeline`、`ConfirmationCard`（大纲/主题）、失败重试卡。

---

## 3. Acceptance Criteria（用户可验证）

1. **场景 D（大纲）**：用户确认证据后，中栏 Timeline 依次出现 Executor 完成说明 + **演示操作 pill**（`agent.presentation`）+ **大纲确认卡**；右栏仍不出现（无 `html_code`）。
2. **场景 C 无退化**：检索阶段仍只显示真实搜索/阅读/摘要 pill（M3-001 能力保持）。
3. **无旧阶段卡片墙**：用户在工作区中栏**看不到**「理解/澄清/规划/素材收集…」六格阶段卡片墙或 `BriefSummary` 18 维表。
4. **无重复 narration**：Timeline 中不出现「进入 RESEARCHING」类 `stage.started` 内部 label 气泡（PRD §3.2.2 废弃 UI）。
5. **USE_LANGGRAPH=false**：上述 UI 隐藏同样生效；业务流程与 T-014 通过时一致。

---

## 4. Technical Checks（自动验收）

1. `$PY -m pytest backend/tests/test_langgraph_executor_outline.py -v` — 新增 pass（≥3 用例）。
2. `$PY -m pytest backend/tests/test_langgraph_executor.py backend/tests/test_langgraph_checkpoint.py -v` — 无回归。
3. `cd frontend && npm run test -- --run src/test/agentTimelineAdapter.test.ts src/test/streamMessage.test.ts` — pass。
4. `cd frontend && npm run type-check && npm run lint && npm run build` — pass。
5. `VITE_USE_MOCK=false` + 后端 8099：澄清→检索→大纲确认卡全链路 Timeline 无 `stage.*` 合成项（Tester 报告标注真实联调或降级）。
6. Vite `server.proxy['/api']` 指向 8099；`VITE_API_BASE_URL=/api`。
7. 无硬编码 API Key。

---

## 5. 涉及文件清单

| 操作 | 文件路径 | 说明 |
|------|---------|------|
| 修改 | `backend/src/workflow/graph/graph.py` | 增加 `executor_outline` 节点或条件边（research_done → outline） |
| 修改 | `backend/src/workflow/graph/nodes.py` | `executor_outline_node` |
| 修改 | `backend/src/workflow/graph/runner.py` | outline 段 run/resume |
| 修改 | `backend/src/workflow/graph/integration.py` | `run_executor_outline_if_enabled`；`OutlineNode` 钩子 |
| 修改 | `backend/src/services/pipeline/outline.py` | `emit_agent_presentation(outline_ready)` |
| 修改 | `backend/src/workflow/nodes/pipeline_nodes.py` | `OutlineNode` LangGraph 分支 |
| **新增** | `backend/tests/test_langgraph_executor_outline.py` | presentation + outline executor 单测 |
| 修改 | `frontend/src/components/agent-timeline/agentTimelineAdapter.ts` | `hasAgentEvents` 时禁用 legacy stage 合成 |
| 修改 | `frontend/src/utils/streamMessage.ts` | 加固 gate/internal label 过滤 |
| 修改 | `frontend/src/components/TaskStream.tsx` | 移除/隐藏遗留阶段卡片与 BriefSummary 引用 |
| 删除或停用 | `frontend/src/components/BriefSummaryGuide.tsx` | 无引用则删除；CSS 一并清理 |
| 修改 | `frontend/src/test/agentTimelineAdapter.test.ts` | 覆盖 legacy 禁用场景 |
| 可选 | `frontend/src/utils/agentStageCards.ts` | 标记 deprecated 或移除仅 UI 用的导出 |

---

## 6. 实现步骤（≤ 8 步）

### Step 1 — `executor_outline_node` + state 字段

`state.py` 增加 `executor_outline_done: bool`。节点内调用 `generate_deck_outline` 核心逻辑并 emit `agent.presentation`。

### Step 2 — 图路由

`executor_research → executor_outline → END`（仍无 verifier）。`executor_outline_done` 幂等跳过。

### Step 3 — `outline.py` 双路径

抽取 `execute_outline_step(..., emit_events: bool)`；LangGraph 路径 `emit_events=True` 且 emit presentation；flag off 保持原样并可补 presentation 一次。

### Step 4 — `OutlineNode` 集成

与 M3-001 `ResearchNode` 相同模式：`run_executor_outline_if_enabled` 成功则跳过重复 pipeline emit。

### Step 5 — `agentTimelineAdapter` 收紧 legacy

当 `hasAgentEvents === true`：

- `legacyNarration = []`（已实现）且 `legacySupplementaryItems` 不再从 `stage.*` / `tool.*` 合成 search/read
- 移除 `appendResearchWaitingNarration` 在已有 plan 时的兜底（或仅 INIT 阶段保留）

### Step 6 — `TaskStream` 清理

确认无 `AGENT_STAGE_CARDS` 渲染；移除 `BriefSummaryGuide` import/使用；澄清期仅 `ClarificationHistory` + Timeline。

### Step 7 — 单测

- 后端：mock outline，断言 `emit_agent_presentation` 一次
- 前端：`hasAgentEvents` 时 `stage.progress` 不进 Timeline；`streamMessage` 不提升 internal label

### Step 8 — 联调验收

`USE_LANGGRAPH=true` + `VITE_USE_MOCK=false`，端口 5199/8099，走 PRD §3.2.5 场景 C→D。

---

## 7. 约束与边界

- **M4 Verifier** 不在本任务。
- **右栏 html_code 门禁**（ARCHITECTURE §5.1）若已有实现则不回退；本任务不强制改 SlidePanel。
- **user_gate=true**：完成后 Orchestrator 必须暂停等待用户确认 Timeline UI。
