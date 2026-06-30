# Agent 架构说明

> 2026-06-27 修订 · 目标运行时：**Coordinator → Planner → Executor → Verifier**（C→P→E→V）  
> 编排：**LangGraph**（或同等 Agent 图编排框架），不是纯工作流状态机。

---

## 1. 产品定位

本系统是 **Agent 驱动的 PPT 生成产品**，不是「固定步骤工作流 + 进度条」。  
用户在中栏看到的是 **Agent Timeline**（类似 Genspark）：自然语言说明、任务计划卡、搜索/阅读/演示/校验事件，随真实执行逐条追加。

---

## 2. 目标架构：C→P→E→V

```mermaid
stateDiagram-v2
    [*] --> Coordinator
    Coordinator --> ClarifyGate: need_clarification
    ClarifyGate --> Coordinator: user_submitted
    Coordinator --> Planner: slots_ready
    Planner --> Executor: plan_ready
    Executor --> Verifier: step_artifact
    Verifier --> Executor: pass
    Verifier --> Planner: fail_replan
    Executor --> [*]: all_done
```

### 2.1 Coordinator

**职责**：用户输入进入任务链路前的预处理与澄清门禁。

| 能力 | 说明 |
|------|------|
| Query 改写 | `normalized_query` |
| 意图识别 | `intent` |
| 槽位抽取 | `slots` / `missing_slots` |
| 上下文组织 | `context_pack` |
| 澄清判断 | `need_clarification` |
| 澄清产出 | `clarification_questions`、思考过程 `traceEvents`、`introMessage` |

**输出包（给 Planner）**：

```text
normalized_query, intent, slots, missing_slots,
context_pack, need_clarification, clarification_questions
```

**澄清 UX**：Anygen 式（见 PRD §3.2.1），归属 Coordinator 阶段；澄清完成后再进入 Planner。

**事件**：`agent.narration`（role=coordinator）、`clarify.trace`、`confirmation.required`（澄清卡）

### 2.2 Planner

**职责**：基于 Coordinator 输出拆任务计划。

**输出**：

- 任务步骤 1…N（**N 由模型拆解**，可为 1 步；产出的每一步必须可展示）
- 每步：做什么、用什么工具/能力、预期产出
- `agent.narration`（role=planner）
- `agent.plan`（计划 artifact + SSE）

**前端**：`AgentPlanCard` —「深入思考 · 总计 N 项任务」，步骤状态 `pending | running | completed | failed`。

### 2.3 Executor

**职责**：按 Planner 计划逐步执行。

| 能力 | 示例 |
|------|------|
| 检索 | 博查 API → `agent.search` |
| 阅读/整理 | 来源 URL → `agent.read` |
| 大纲 / 主题 / 配图 / HTML | `agent.presentation` |
| 持久化 | artifact、`slides.html_code` |
| 进度 | `agent.plan.step` 状态更新 |

**原则**：仅真实发生的动作才发对应 Timeline 事件（无搜索不出搜索 pill）。

### 2.4 Verifier

**职责**：校验 Executor 产物。

| 校验对象 | 失败时 |
|----------|--------|
| brief / outline / theme / HTML | 生成修复子计划 |
| 页空、损坏、缺页 | `agent.verify.issue` + 新 `agent.plan` |

校验摘要为用户可见文案，**不是**模型内部 CoT。

---

## 3. LangGraph 编排（目标实现）

采用 **LangGraph** 将四角色实现为图节点，共享 **TaskState**（可持久化到 SQLite + checkpoint）。

### 3.1 推荐图结构

```text
graph:
  coordinator_node
    → (conditional) clarify_interrupt → 等待用户 → coordinator_node
    → planner_node
    → executor_loop:
        executor_step_node → verifier_node
          → (pass) next step | (fail) planner_repair_node → executor_step_node
    → END
```

### 3.2 TaskState（核心字段）

```python
# 示意 — 实现时以 pydantic/TypedDict 为准
task_id: str
current_role: Literal["coordinator", "planner", "executor", "verifier"]
coordinator_output: CoordinatorOutput | None
plan: TaskPlan | None          # steps[], 每步 tool + expected_artifact
plan_run_id: str | None        # 修复时新 plan 新 run
active_step_index: int
artifacts: dict
need_clarification: bool
awaiting_user: bool            # 大纲/主题/澄清门禁
```

### 3.3 与现有代码的关系

| 现有 | 迁移策略 |
|------|----------|
| `orchestrator.py` + `WorkflowNode` | 逐步替换为 LangGraph graph；节点内复用 `clarify.py`、`research`、`outline`、`slide_service` 等 |
| `transition_task` / `TaskStage` | 保留对外 `current_stage` 兼容；内部由 graph state 驱动 |
| `confirmation_service` | 保留 API；graph 在 `awaiting_user` 时 interrupt |
| SSE `workflow` 事件 | 扩展 `agent.*` 类型；Timeline 消费 |

### 3.4 技术选型

| 项 | 选型 |
|----|------|
| Agent 编排 | **LangGraph**（首选）；评估 LangChain tools 封装检索/配图 |
| 状态持久化 | LangGraph checkpoint + 现有 SQLite `workflow_events` |
| 流式 | 保留 SSE；graph 节点 emit `agent.narration` / `clarify.trace` 等 |
| 单用户本地 | 无需分布式 graph；async 单进程即可 |

---

## 4. Agent 事件契约（Timeline 数据源）

持久化于 `workflow_events`，SSE `event=workflow` 推送。

| type | 说明 | publicPayload 要点 |
|------|------|---------------------|
| `agent.narration` | 角色自然语言说明 | `role`, `text` |
| `agent.plan` | 计划卡全量/增量 | `planId`, `title`, `steps[]` |
| `agent.plan.step` | 单步状态变更 | `stepId`, `status` |
| `agent.search` | 搜索 pill | `query`, `url?` |
| `agent.read` | 阅读 pill | `url`, `title` |
| `agent.summary` | 阶段摘要（非 CoT） | `text`, `viewRef?` |
| `agent.presentation` | 演示操作 | `action`, `detail` |
| `agent.verify.issue` | 校验问题 | `text`, `slideIndex?` |
| `clarify.trace` | Coordinator 思考块 | `traceEvents[]` |
| `confirmation.required` | 澄清/大纲/主题门禁 | `kind` |
| `stage.*` / `tool.*` | 兼容旧事件 | 逐步收敛到 `agent.*` |

**禁止进入 publicPayload**：prompt、token、raw LLM、chain_of_thought、tool 参数详情。

---

## 5. 前端 Agent Timeline

实现目录：`frontend/src/components/agent-timeline/`

| 组件 | 对应事件 |
|------|----------|
| `AgentNarration` | `agent.narration` |
| `AgentPlanCard` | `agent.plan` + `agent.plan.step` |
| `AgentEventPill` | `agent.search` / `agent.read` / `agent.summary` |
| `AgentPresentationAction` | `agent.presentation` |
| `AgentVerifyIssue` | `agent.verify.issue` |

`agentTimelineAdapter.ts` 将 `snapshot`、`workflowEvents`、`planSteps`、`evidence`、`slides`、`clarification_form` 等归一为 **有序 TimelineItem[]**。

### 5.1 右侧预览门禁

```text
showPreviewPanel = slides.some(s => s.html_code?.trim().length > 0)
```

无真实 `html_code`：右栏不出现、中栏居中；不展示大纲/需求摘要/空预览。  
有 `html_code`：右栏仅 HTML 幻灯片预览。

### 5.2 废弃/隐藏 UI

- 旧 Agent 阶段卡片墙（理解/澄清/规划/素材…）
- BriefSummary 长字段表、18 维默认展开、来源标签
- 右侧大纲/主题/需求摘要
- Debug Drawer、工具参数展示

---

## 6. 当前实现快照（迁移中）

截至 2026-06-27 晚：

**已具备**

- 澄清（`clarify.py` + Guide Mode + `introMessage` + 15s 自动提交 +「全部跳过」）
- 澄清提交后只读历史卡（`ClarificationHistory`）
- Agent Timeline（`agent.*` 事件 + `agentTimelineAdapter`）
- 联网检索 / 大纲 / 主题门禁 / 逐页 HTML + verifier
- SSE + `workflow_events` 回放

**M2 已起步（默认未切换主路径）**

- `backend/src/workflow/graph/` — LangGraph Coordinator→Planner 图
- `integration.py` — `USE_LANGGRAPH` 开关；澄清后 `ResearchNode` 入口调用图
- 环境变量 `USE_LANGGRAPH=false`（`backend/.env.example`）

**M2–M5 已完成（2026-06-28）**

- LangGraph 全图：Coordinator → Planner → Executor(research/outline) → Verifier → repair replan
- `USE_LANGGRAPH=true` 默认主路径；`false` 回退 orchestrator
- Agent Timeline 消费 `agent.*`；废弃 stage.* 合成 UI

**后续可选**

- 持久 checkpointer（SQLite）
- orchestrator 完全由 graph 替代（slide 生成段迁入 graph）
- `confirmation.required` 事件统一门禁

---

**历史快照（迁移前）**

**尚未闭环（已解决项归档）**

- ~~LangGraph 与 orchestrator 主路径切换~~ → M5
- ~~Executor 环 + Verifier 修复 replan~~ → M3–M4
- `confirmation.required` 事件统一门禁 — 仍可选增强

---

## 7. 迁移阶段建议

| 阶段 | 内容 |
|------|------|
| M1 | 事件契约 + `agent.narration` / `agent.plan`；前端 Agent Timeline 骨架 |
| M2 | LangGraph 图：Coordinator + Clarify interrupt + Planner |
| M3 | Executor 环 + 搜索/阅读/演示事件；隐藏旧 UI |
| M4 | Verifier + 修复 replan；右栏 html_code 门禁落地 |
| M5 | 下线旧 orchestrator 主路径 |

---

## 8. 文档关联

| 文档 | 内容 |
|------|------|
| `docs/PRD.md` | 产品功能、澄清 UX、Timeline 验收场景 |
| `docs/api-contracts.md` | API（随 `agent.plan` 等扩展同步） |
| `docs/CLARIFY_PROMPTS.md` | Coordinator 澄清提示词 |
