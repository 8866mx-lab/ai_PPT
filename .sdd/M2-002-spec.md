# M2-002 — LangGraph Clarify Interrupt 恢复（checkpoint 闭环）

> 生成日期：2026-06-27  
> 阶段：C→P→E→V 迁移 M2（第二步）  
> 前置：M2-001（Coordinator+Planner 骨架）已合入，T-001~T-014 全部 passed

---

## 1. 基本信息

| 字段 | 值 |
|------|----|
| **id** | M2-002 |
| **title** | LangGraph Clarify Interrupt 恢复 —— 澄清提交后 graph 从 checkpoint 继续推进至 Planner |
| **type** | backend |
| **依赖** | M2-001（`graph/` 骨架已存在） |
| **feature flag** | `USE_LANGGRAPH=true` 时生效，`false` 时现有 orchestrator 路径不变 |

---

## 2. 描述

**现状**：

当 `USE_LANGGRAPH=true` 时，`ResearchNode` 在收到新消息后调用 `run_coordinator_planner_if_enabled`。  
- 若 `need_clarification=True`，图走到 `await_user` 分支后直接路由到 `END`（无 checkpoint），返回 `awaiting_user=True`，`run_coordinator_planner_if_enabled` 返回 `False`。  
- 后续用户提交澄清答案 → `confirmation_service.submit_clarification` → `schedule_advance` → `ResearchNode` 被重新触发，再次调用 `run_coordinator_planner_if_enabled`，此时 `need_clarification=False`，图从 `START` 重跑 coordinator，再走到 `planner`。  
- **问题**：重跑 coordinator 是冗余的，且没有利用 LangGraph 的 interrupt/resume 语义；澄清后恢复的语义不明确，Planner 旁白也不一定在正确时机触发。

**目标（本任务）**：

在 `USE_LANGGRAPH=true` 路径下，利用 LangGraph 的 **`interrupt`（`NodeInterrupt`）机制** 和 **内存 checkpoint（`MemorySaver`）**，实现：

1. Coordinator 判断需要澄清时，在 `coordinator_node` 内调用 `NodeInterrupt` 暂停图执行，同时将 `thread_id=task_id` 的状态持久化到 `MemorySaver`。
2. 用户提交澄清后，`confirmation_service.submit_clarification` 通过 **`resume_coordinator_planner_if_enabled`** 函数恢复同一 `thread_id` 的图，将 `need_clarification` 置为 `False`，图从 `coordinator` 后继续推进到 `planner_node`。
3. `planner_node` 旁白事件（`agent.narration role=planner`）在澄清恢复后**有且仅触发一次**。
4. `USE_LANGGRAPH=false` 路径行为**完全不变**（零风险回退）。

---

## 3. Acceptance Criteria（用户可验证）

> 因本任务是后端基础设施层（`user_gate: false`，无前端界面改动），验收标准以技术可观察行为描述，运维/研发可直接核查。

1. **澄清后 Planner 旁白准时出现**：前端 Timeline 在用户提交澄清答案后，只出现**一条** `agent.narration (role=planner)` 的"需求已对齐，正在规划…"气泡（不重复、不丢失）。  
2. **USE_LANGGRAPH=false 零回归**：将 `.env` 中 `USE_LANGGRAPH` 设为 `false`，提交澄清后 PPT 生成流程与 M2 之前完全一致，无任何报错或行为变化。  
3. **重复提交幂等**：对同一 `task_id` 调用两次 `resume_coordinator_planner_if_enabled`，图只推进一次（第二次识别到图已完成，直接返回 `False` 无副作用）。

---

## 4. Technical Checks（自动验收）

1. `$PY -m pytest backend/tests/test_langgraph_checkpoint.py -v` — 全部 pass（新增测试文件，见第 6 节）。
2. `$PY -m pytest backend/tests/test_langgraph_integration.py -v` — 原有 4 条用例继续 pass（无回归）。
3. `$PY -m pytest backend/tests/test_langgraph_graph.py -v` — 原有 2 条用例继续 pass。
4. `$PY -m ruff check backend/src/workflow/graph backend/src/services/confirmation_service.py` — 无新增 lint 错误。
5. `$PY -m mypy backend/src/workflow/graph backend/src/services/confirmation_service.py --ignore-missing-imports` — 无新增类型错误。
6. 无硬编码 API Key、密钥或密码出现在任何修改文件中。

---

## 5. 涉及文件清单

| 操作 | 文件路径 | 说明 |
|------|---------|------|
| 修改 | `backend/src/workflow/graph/graph.py` | 切换为 `interrupt`（`NodeInterrupt`）+ `MemorySaver` checkpoint 编译图 |
| 修改 | `backend/src/workflow/graph/nodes.py` | `coordinator_node` 澄清分支改为 `raise NodeInterrupt(...)` |
| 修改 | `backend/src/workflow/graph/runner.py` | 新增 `resume_coordinator_planner_graph(task_id)` 函数 |
| 修改 | `backend/src/workflow/graph/integration.py` | 新增 `resume_coordinator_planner_if_enabled(task_id)` 导出函数 |
| 修改 | `backend/src/services/confirmation_service.py` | `submit_clarification` 末尾：LangGraph enabled 时调用 `resume_coordinator_planner_if_enabled` |
| **新增** | `backend/tests/test_langgraph_checkpoint.py` | Interrupt / resume 路径单测（详见第 6 节） |
| 不变 | `backend/src/workflow/orchestrator.py` | `schedule_advance` 调用链保持原样 |
| 不变 | `backend/src/workflow/graph/state.py` | 无需修改 |
| 不变 | `backend/src/workflow/checkpoints.py` | 与 LangGraph checkpointer **完全无关**，不修改 |

---

## 6. 实现步骤（≤ 8 步）

### Step 1 — 改造图编译：引入 `MemorySaver` + `interrupt_before`

`graph.py` 修改 `build_coordinator_planner_graph()`：

```python
from langgraph.checkpoint.memory import MemorySaver

def build_coordinator_planner_graph():
    graph = StateGraph(TaskGraphState)
    graph.add_node("coordinator", coordinator_node)
    graph.add_node("planner", planner_node)
    graph.add_edge(START, "coordinator")
    graph.add_conditional_edges(
        "coordinator",
        route_after_coordinator,
        {"await_user": END, "planner": "planner"},
    )
    graph.add_edge("planner", END)
    checkpointer = MemorySaver()
    return graph.compile(checkpointer=checkpointer, interrupt_before=["planner"])
```

> **说明**：`interrupt_before=["planner"]` 让图在进入 `planner_node` 前自然暂停——当 `coordinator` 路由到 `await_user` 时图在 `END` 前停止；当路由到 `planner` 时图在 `planner` 前挂起，等待 resume 继续执行。  
> 注意：若 `route_after_coordinator` 返回 `"await_user"` → `END`，图实际在 coordinator 结束后直接走 END，不会到达 planner，interrupt_before 对此分支无影响。  
> **替代方案**：若 langgraph 版本不支持 `interrupt_before` 与条件路由结合，改用在 `coordinator_node` 内判断 `need_clarification` 时 `raise NodeInterrupt("awaiting_user")`，效果等价；选择其中一种，以实际 langgraph 版本 API 为准。

### Step 2 — `runner.py`：增加 `thread` 配置和 resume 函数

```python
async def run_coordinator_planner_graph(task_id, *, user_message="") -> TaskGraphState:
    """首次调用，用 task_id 作为 thread_id。"""
    config = {"configurable": {"thread_id": task_id}}
    initial: TaskGraphState = {"task_id": task_id, "user_message": user_message}
    graph = get_coordinator_planner_graph()
    result = await graph.ainvoke(initial, config=config)
    ...
    return result


async def resume_coordinator_planner_graph(task_id: str) -> TaskGraphState:
    """在澄清提交后恢复已暂停的 graph（need_clarification → False）。"""
    config = {"configurable": {"thread_id": task_id}}
    graph = get_coordinator_planner_graph()
    # 更新 state 中的 need_clarification，然后 resume
    await graph.aupdate_state(config, {"need_clarification": False, "awaiting_user": False})
    result = await graph.ainvoke(None, config=config)  # None = 从 checkpoint 恢复
    logger.info(
        "LangGraph resumed after clarify",
        extra={"task_id": task_id, "planner_done": result.get("planner_done")},
    )
    return result
```

### Step 3 — `integration.py`：新增 `resume_coordinator_planner_if_enabled`

```python
async def resume_coordinator_planner_if_enabled(task_id: str) -> bool:
    """Resume graph after user submits clarification answers.

    Returns True if graph was resumed and planner_done=True.
    Returns False if USE_LANGGRAPH=false or graph already completed.
    """
    if not langgraph_enabled():
        return False

    from src.workflow.graph.runner import resume_coordinator_planner_graph

    result = await resume_coordinator_planner_graph(task_id)
    logger.info(
        "LangGraph resumed after clarify",
        extra={"task_id": task_id, "planner_done": result.get("planner_done")},
    )
    return bool(result.get("planner_done"))
```

### Step 4 — `confirmation_service.py`：澄清提交后调用 resume

在 `submit_clarification` 的末尾，**在 `schedule_advance(task_id)` 调用之前**插入：

```python
# LangGraph resume（USE_LANGGRAPH=true 时才实际执行，否则 no-op）
from src.workflow.graph.integration import resume_coordinator_planner_if_enabled
await resume_coordinator_planner_if_enabled(task_id)

schedule_advance(task_id)
```

> **约束**：`resume_coordinator_planner_if_enabled` 必须在 `schedule_advance` 之前调用，确保 LangGraph 路径的 planner 旁白事件在 orchestrator 触发 ResearchNode 之前已发出，避免顺序错乱。  
> `USE_LANGGRAPH=false` 时 `resume_coordinator_planner_if_enabled` 立即返回 `False`，`schedule_advance` 正常执行，行为与改动前完全一致。

### Step 5 — `nodes.py`：确认 `coordinator_node` 澄清分支语义

确认 `coordinator_node` 在 `need_clarification=True` 时已通过 `route_after_coordinator` 路由到 `END`（现有代码）。  
若选择 Step 1 的"NodeInterrupt 方案"，则在 `coordinator_node` 内：

```python
from langgraph.errors import NodeInterrupt
if need_clarification:
    raise NodeInterrupt("awaiting_user_clarification")
```

两种方案二选一，保持 `route_after_coordinator` 逻辑不变（单测不需修改）。

### Step 6 — `state.py`：无需修改

`TaskGraphState` 已包含 `need_clarification: bool` 和 `awaiting_user: bool`，字段充足。

### Step 7 — 幂等保护（runner.py）

在 `resume_coordinator_planner_graph` 中，调用 `aupdate_state` 前先检查图当前状态：

```python
current = await graph.aget_state(config)
if current and current.values.get("planner_done"):
    logger.info("LangGraph already completed for task_id=%s, skip resume", task_id)
    return dict(current.values)
```

### Step 8 — 新增测试文件（关键）

新建 `backend/tests/test_langgraph_checkpoint.py`，覆盖以下 4 个场景：

1. `test_interrupt_sets_awaiting_user`：首次调用 `run_coordinator_planner_graph`，mock `coordinator_node` 返回 `need_clarification=True`，断言返回 state 中 `awaiting_user=True` 且 `planner_done` 不为 `True`。
2. `test_resume_after_clarify_runs_planner`：首次调用后再调用 `resume_coordinator_planner_graph`（mock `planner_node`），断言 `planner_done=True`。
3. `test_resume_idempotent`：对已完成的 thread 再次调用 `resume_coordinator_planner_graph`，断言不二次触发 `planner_node`（通过 mock call_count 验证）。
4. `test_resume_skipped_when_disabled`：`USE_LANGGRAPH=false`，调用 `resume_coordinator_planner_if_enabled`，返回 `False`，无任何副作用。

---

## 7. 测试策略

| 层级 | 内容 | 工具 |
|------|------|------|
| 单元测试 | `test_langgraph_checkpoint.py` 4 用例（Step 8）+ 原有 6 用例（无回归） | pytest + AsyncMock |
| 集成冒烟 | `USE_LANGGRAPH=true`：启动后端，通过 `POST /api/tasks/{id}/messages` 触发澄清，然后 `POST /api/tasks/{id}/confirm_clarification`，观察 SSE stream 中 `agent.narration(role=planner)` 是否出现且仅出现一次 | 手动 / curl |
| 回归 | `USE_LANGGRAPH=false`：同上操作，确认无任何行为变化 | 手动 / curl |
| 静态分析 | ruff + mypy 覆盖修改文件，无新增错误 | CI / 本地 |

---

## 8. 约束与边界

- **不破坏 orchestrator 主路径**：所有对 `confirmation_service.py` 的改动均为「feature-flag 守护的可选调用」，`USE_LANGGRAPH=false` 时代码路径与改动前字节级等价。
- **不泄露密钥**：`MemorySaver` 为进程内内存存储，无网络 IO；无需任何新的 API Key 配置。
- **最小改动**：不修改 `orchestrator.py`、`TaskStage`、`checkpoints.py`（SQLite 业务 checkpoint）、前端任何文件。
- **LangGraph 版本**：使用 `pyproject.toml` 中已锁定的 `langgraph` 版本；若 `MemorySaver` / `NodeInterrupt` API 不在当前版本中，Developer 应在 Step 1 / Step 5 前先核查 `import langgraph; print(langgraph.__version__)`，选择与版本相符的等价 API。
- **进程重启后 MemorySaver 状态丢失**：M2 阶段可接受（开发验证用途）；生产级持久 checkpointer 留到 M3/M4 评估。
