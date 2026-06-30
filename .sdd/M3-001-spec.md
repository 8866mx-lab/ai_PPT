# M3-001 — Executor LangGraph 环骨架 + 检索阶段 agent.* 事件收敛

> 生成日期：2026-06-27  
> 阶段：C→P→E→V 迁移 M3（第一步）  
> 前置：M2-002 PASS；T-001~T-014 PASS

---

## 1. 基本信息

| 字段 | 值 |
|------|----|
| **id** | M3-001 |
| **title** | Executor LangGraph 环骨架 — 检索/归纳阶段 `agent.search` / `agent.read` / `agent.summary` / `agent.plan.step` 从 Executor 节点收敛 |
| **type** | backend |
| **依赖** | M2-002（`graph/` Coordinator→Planner + MemorySaver interrupt/resume） |
| **feature flag** | `USE_LANGGRAPH=true` 时生效；`false` 时 orchestrator + `research.py` 路径**零回归** |
| **user_gate** | `false`（后端基础设施，Agent/Tester 自动验收） |

---

## 2. 描述

### 现状

- LangGraph 图止于 `planner_node → END`（`graph.py`）。
- `ResearchNode` 在 `USE_LANGGRAPH=true` 时先调 `run_coordinator_planner_if_enabled`，再**始终**调用 `run_research_pipeline`；后者在模块内直接 emit `agent.plan` / `agent.search` / `agent.read` / `agent.summary` / `agent.plan.step`（角色混杂 planner+executor）。
- `planner_node` 仅 emit 一条 `agent.narration`，计划卡与检索事件仍走 orchestrator 路径。
- ARCHITECTURE §3.1 目标：`planner_node → executor_loop(executor_step_node → verifier_node) → END`；**M4 才引入 Verifier replan**，本任务只落地 **research 阶段单步 Executor** + 环骨架占位。

### 目标（本任务）

在 `USE_LANGGRAPH=true` 路径下：

1. **扩展图结构**：`coordinator → (clarify\|planner) → executor_research_node → END`（`verifier_node` 本任务不实现，留 M4）。
2. **新增 `executor_research_node`**：复用 `research.py` 业务逻辑（博查检索、`httpx.AsyncClient(trust_env=False)`、证据落盘），但 **Timeline 事件仅由 Executor 角色 emit**（`agent.search` / `agent.read` / `agent.summary` / `agent.plan.step`；`agent.narration role=executor`）。
3. **`planner_node` 收敛计划事件**：将 `agent.plan` + planner 旁白从 `run_research_pipeline` 抽到 planner 阶段（`planner_node` 或共享 `plan_research_steps()` helper），LangGraph 开启时 `research.py` **不再重复** emit planner 级事件。
4. **`ResearchNode` 集成**：LangGraph 开启时通过 graph runner 跑完 planner+executor 检索段，**禁止**再直接 `run_research_pipeline` 发事件；关闭时保持现有 `run_research_pipeline` 调用不变。
5. **interrupt/resume 兼容**：延续 M2-002 `MemorySaver` + `interrupt_before=["planner"]` 澄清语义；澄清后 resume 应能继续执行 planner → executor_research（Developer 需验证 non-clarify 直进路径同样能执行 planner+executor，必要时在 runner 增加 `resume_planner_segment` 或调整 interrupt 策略，见 Step 3）。

### 不在本任务范围

- `verifier_node` / replan（M4）
- `agent.presentation`（大纲阶段，M3-002）
- 前端 UI 改动（M3-002）
- 下线 `orchestrator.py` 主路径（M5）

---

## 3. Acceptance Criteria（可观察行为）

> `user_gate=false`：以下由 Tester 通过 pytest + 可选 SSE 冒烟验证。

1. **Executor 事件来源收敛**：`USE_LANGGRAPH=true` 且完成检索后，`workflow_events` 中 `agent.search` / `agent.read` / `agent.summary` 均由 graph executor 路径产生；同一 task 不出现 planner+executor **重复** plan 卡或重复 search pill。
2. **检索跳过路径**：`research_mode=skip` 或 `SEARCH_API_KEY` 缺失时，executor 仍 emit 一条 `agent.narration role=executor` 说明跳过，**不** emit `agent.search`；证据仍落盘。
3. **USE_LANGGRAPH=false 零回归**：`USE_LANGGRAPH=false` 时澄清→规划→检索全流程与 M2 完成后行为一致；`pytest backend/tests/test_langgraph_*.py` 原有用例全部 pass。
4. **幂等**：对同一 `task_id` 重复调用 executor 段 runner，不二次 emit 已完成检索的 search/read 事件（通过 state 字段 `executor_research_done` 或等价 idempotency 保护）。

---

## 4. Technical Checks（自动验收）

1. `$PY -m pytest backend/tests/test_langgraph_executor.py -v` — 全部 pass（新增，≥5 用例，见 §6 Step 8）。
2. `$PY -m pytest backend/tests/test_langgraph_checkpoint.py backend/tests/test_langgraph_integration.py backend/tests/test_langgraph_graph.py -v` — 无回归。
3. `$PY -m ruff check backend/src/workflow/graph backend/src/services/pipeline/research.py backend/src/workflow/nodes/pipeline_nodes.py` — 无新增错误。
4. `$PY -m mypy backend/src/workflow/graph backend/src/services/pipeline/research.py --ignore-missing-imports` — 无新增类型错误。
5. 检索适配器调用保持 `trust_env=False`（`search_adapter` 不得回退）。
6. 无硬编码 API Key；真实 Key 不进 docs/.sdd。
7. （可选冒烟）`USE_LANGGRAPH=true` + `VITE_USE_MOCK=false`：澄清完成后 Timeline 出现 PlanCard → 搜索/阅读 pill → 摘要 pill（场景 C，PRD §3.2.5）。

---

## 5. 涉及文件清单

| 操作 | 文件路径 | 说明 |
|------|---------|------|
| 修改 | `backend/src/workflow/graph/state.py` | 增加 `executor_research_done`、`plan_id`、`active_step_index` 等 |
| 修改 | `backend/src/workflow/graph/graph.py` | `planner → executor_research → END`；可重命名为 `build_coordinator_planner_executor_graph` |
| **新增** | `backend/src/workflow/graph/executor.py` | `execute_research_step(session, task_id, ...)` — 纯执行+emit，供 node 调用 |
| 修改 | `backend/src/workflow/graph/nodes.py` | `planner_node` emit `agent.plan`；新增 `executor_research_node` |
| 修改 | `backend/src/workflow/graph/runner.py` | 扩展 run/resume 覆盖 executor 段；idempotency |
| 修改 | `backend/src/workflow/graph/integration.py` | 新增 `run_executor_research_if_enabled`；调整 `run_coordinator_planner_if_enabled` 返回值语义 |
| 修改 | `backend/src/services/pipeline/research.py` | 抽出核心逻辑；`emit_timeline_events: bool` 或 LangGraph 守护，避免双发 |
| 修改 | `backend/src/workflow/nodes/pipeline_nodes.py` | `ResearchNode.run` LangGraph 分支 |
| **新增** | `backend/tests/test_langgraph_executor.py` | Executor 节点与事件收敛单测 |
| 不变 | `backend/src/workflow/orchestrator.py` | M5 前不删主路径 |
| 不变 | `frontend/**` | 本任务不改前端 |

---

## 6. 实现步骤（≤ 8 步）

### Step 1 — 扩展 `TaskGraphState`

在 `state.py` 增加字段（`total=False`）：

```python
plan_id: str | None
executor_research_done: bool
active_step_index: int  # 环骨架占位，本任务固定 0→1
metadata: dict[str, Any]  # 可存 research_skipped
```

### Step 2 — 抽取 `execute_research_step`（`executor.py`）

从 `run_research_pipeline` 抽出：

- **输入**：`session`, `task_id`, `user_message`, `brief`, `plan_id`, `steps_raw`
- **输出**：`(plan, items, search_skipped)`
- **emit**：仅 `role=executor` 的 narration + `agent.search` / `agent.read` / `agent.summary` + `agent.plan.step`
- **不 emit**：`agent.plan`、planner narration（留给 planner 阶段）
- 检索调用沿用 `search_adapter.web_search`（内部 `trust_env=False`）

### Step 3 — 扩展图 + runner interrupt 策略

`graph.py`：

```text
START → coordinator → (await_user|planner) → executor_research → END
```

- `planner` 边改为连 `executor_research`，不再直连 `END`
- **澄清 interrupt**：保持 M2 `interrupt_before=["planner"]` + `resume_coordinator_planner_graph`
- **非澄清直进**：`run_coordinator_planner_graph` 在 coordinator→planner 挂起后，runner 内**自动** `ainvoke(None)` 一次执行 planner（若 `need_clarification=False`），再继续 executor；或在 ResearchNode 调用新的 `run_planner_executor_segment(task_id)` 封装此逻辑
- 经验约束：resume 仍在 `schedule_advance` **之前**；`aupdate_state(..., as_node="coordinator")` 语义保持不变

### Step 4 — `planner_node` 收敛 `agent.plan`

`planner_node` 在 narration 之后：

1. 调 `agent_service._stage_planning` + `_save_plan_steps`
2. `emit_agent_plan` + 第一步 `agent.plan.step status=running`（若存在步骤）
3. 将 `plan_id`、`steps_raw` 写入 graph state 供 executor 使用

LangGraph 开启时 `research.py` 顶部 planner 段**跳过**（由 flag 或参数控制）。

### Step 5 — `executor_research_node`

```python
async def executor_research_node(state: TaskGraphState) -> TaskGraphState:
    if state.get("executor_research_done"):
        return state
    # load brief from artifact_store
    plan, items, skipped = await execute_research_step(...)
    return {**state, "executor_research_done": True, "current_role": "executor", ...}
```

### Step 6 — `integration.py` + `ResearchNode`

```python
async def run_executor_research_if_enabled(task_id, *, user_message="") -> bool:
    if not langgraph_enabled():
        return False
    # 调用 runner 完成 planner+executor 段（或仅 executor 若 planner_done）
    ...
```

`ResearchNode.run`：

```python
if langgraph_enabled():
    ran = await run_executor_research_if_enabled(ctx.task_id, user_message=ctx.user_message)
    if ran:
        # 仅从 DB 读取 plan/items 构建 NodeOutput，不再 run_research_pipeline
        ...
else:
    # 现有 run_research_pipeline 路径不变
```

### Step 7 — `research.py` 双路径守护

保留 `run_research_pipeline` 作为 `USE_LANGGRAPH=false` 的公开 API；内部实现可委托 `execute_research_step(..., emit_planner_events=True)`。LangGraph 路径 `emit_planner_events=False`。

### Step 8 — 新增测试 `test_langgraph_executor.py`

至少覆盖：

1. `test_executor_emits_search_read_summary` — mock search，断言 emit 调用含 executor 事件类型
2. `test_executor_skips_search_when_unavailable` — 无 key 时不 emit search
3. `test_planner_emits_plan_not_executor` — planner_node mock，断言 `agent.plan` 一次
4. `test_no_duplicate_events_langgraph_on` — planner+executor 全图跑完，emit 计数无重复 plan/search
5. `test_executor_skipped_when_langgraph_disabled` — flag off 时 integration 返回 False，走 research.py
6. （可选）`test_executor_research_idempotent` — 二次调用 `executor_research_done=True` 不重复 emit

---

## 7. 测试策略

| 层级 | 内容 | 工具 |
|------|------|------|
| 单元测试 | `test_langgraph_executor.py` + 原 M2 6 用例回归 | pytest + AsyncMock patch emit |
| 集成冒烟 | `USE_LANGGRAPH=true`，POST message → 澄清 → 观察 SSE 场景 C | curl / 手动 |
| 回归 | `USE_LANGGRAPH=false` 全链路 | pytest 全量 |
| 静态分析 | ruff + mypy 覆盖修改文件 | CI |

---

## 8. 约束与边界

- **系统级经验**：后端业务任务内真实联调口径适用于 M3-002 前端任务；本任务 pytest 必须覆盖 flag 双路径。
- **httpx**：`trust_env=False` 不得移除。
- **Vite 代理**：本任务不改；M3-002 联调时验证 `/api → 8099`。
- **Verifier / replan**：明确不在 M3-001。
- **MemorySaver 进程内限制**：与 M2 相同，可接受；持久 checkpointer 留后续评估。
- **最小改动**：不修改 `tasks.json` T-001~T-014；迁移任务仅 `.sdd/` 维护。
