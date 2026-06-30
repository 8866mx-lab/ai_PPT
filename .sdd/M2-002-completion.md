# M2-002 Completion Report

> 完成日期：2026-06-27  
> 任务：LangGraph Clarify Interrupt 恢复（checkpoint 闭环）

---

## 1. 改动摘要

### 依赖安装
- 使用 `uv pip install` 将 `langgraph==1.2.6` 和 `langchain-core==1.4.8` 安装到 `backend/.venv`（之前未安装）
- 同时安装了 `ruff==0.15.20` 和 `mypy==2.1.0`

### 修改文件

| 文件 | 内容 |
|------|------|
| `backend/src/workflow/graph/graph.py` | 添加 `from langgraph.checkpoint.memory import MemorySaver`；`build_coordinator_planner_graph()` 改为 `graph.compile(checkpointer=MemorySaver(), interrupt_before=["planner"])`；添加返回类型 `-> Any` |
| `backend/src/workflow/graph/runner.py` | 重写：`run_coordinator_planner_graph` 新增 `config={"configurable": {"thread_id": task_id}}` 和 idempotency check；新增 `resume_coordinator_planner_graph(task_id)` 函数 |
| `backend/src/workflow/graph/integration.py` | 新增 `resume_coordinator_planner_if_enabled(task_id)` 函数；添加 `Any` 类型导入；修复返回类型 `dict[str, Any]` |
| `backend/src/workflow/graph/__init__.py` | 导出 `resume_coordinator_planner_if_enabled`；修复 `run_coordinator_planner_graph` 的类型注解 |
| `backend/src/services/confirmation_service.py` | `submit_clarification` 在 `schedule_advance` 前调用 `resume_coordinator_planner_if_enabled`；`confirm_requirements` 同样处理 |

### 新增文件

| 文件 | 内容 |
|------|------|
| `backend/tests/test_langgraph_checkpoint.py` | 4 个单元测试覆盖 interrupt/resume 场景 |

---

## 2. 技术决策说明

### 方案选择：`interrupt_before=["planner"]`（spec Step 1 方案 A）

使用 `interrupt_before=["planner"]` 而非 `raise NodeInterrupt(...)` in coordinator，原因：
- 经实际测试（LangGraph 1.2.6），`interrupt_before` + `aupdate_state(as_node="coordinator")` + `ainvoke(None)` 能正确处理所有场景
- 当 coordinator 路由到 `await_user → END` 时，图正常完成；调用 `aupdate_state(as_node="coordinator", need_clarification=False)` 后，ainvoke(None) 将从 coordinator 后的条件边重新评估 → 路由到 planner → planner 执行 ✓
- 无需修改 `coordinator_node`（spec 要求最小改动）

### `aupdate_state(as_node="coordinator")` 的关键作用

spec 原始伪代码未包含 `as_node` 参数。经实际测试，必须使用 `as_node="coordinator"` 才能使：
1. **非存在 thread（resume 在 run 之前调用）**：创建初始 checkpoint，next=('planner',)，ainvoke(None) 直接执行 planner，不触发 interrupt_before ✓
2. **已完成 thread（coordinator → await_user → END）**：更新 checkpoint，重新评估条件边 → next=('planner',)，ainvoke(None) 执行 planner ✓

若不使用 `as_node="coordinator"`，在 non-existent thread 情况下会创建 next=('coordinator',) 的 checkpoint，导致 ainvoke(None) 重新运行 coordinator 并再次被 interrupt_before 阻断。

### `run_coordinator_planner_graph` 新增 idempotency check

当 `resume_coordinator_planner_if_enabled` 在 `schedule_advance` 之前调用（从 confirm/submit），planner 已完成。ResearchNode 之后调用 `run_coordinator_planner_graph` 时，idempotency check 检测到 `planner_done=True` → 直接返回，不重复执行。

---

## 3. 测试结果

### `test_langgraph_checkpoint.py`（新增 4 条）
```
test_interrupt_sets_awaiting_user         PASSED
test_resume_after_clarify_runs_planner    PASSED
test_resume_idempotent                    PASSED
test_resume_skipped_when_disabled         PASSED
```

### `test_langgraph_integration.py`（原有 4 条，零回归）
```
test_langgraph_disabled_by_default                     PASSED
test_run_coordinator_planner_skipped_when_disabled     PASSED
test_run_coordinator_planner_invokes_graph_when_enabled PASSED
test_run_coordinator_planner_returns_false_when_awaiting_user PASSED
```

### `test_langgraph_graph.py`（原有 2 条，零回归）
```
test_route_after_coordinator_await_user_when_clarifying PASSED
test_route_after_coordinator_planner_when_ready         PASSED
```

**总计：10/10 passed**

### Ruff
- `backend/src/workflow/graph`：无新增 lint 错误 ✓
- `backend/src/services/confirmation_service.py`：仅有 F841（confirm_theme 中 key 变量未使用）和 I001（confirm_theme 中导入顺序）— 均为改动前已存在的 pre-existing 错误，未引入 ✓

### Mypy
- `backend/src/workflow/graph`：无新增类型错误 ✓
- `backend/src/services/confirmation_service.py`：lines 186/252 的 union-attr 错误为改动前已存在的 pre-existing 错误 ✓

---

## 4. USE_LANGGRAPH=false 零回归保证

`resume_coordinator_planner_if_enabled` 在 `langgraph_enabled()` 返回 False 时立即返回 False，不执行任何副作用。`submit_clarification` 和 `confirm_requirements` 的 `schedule_advance` 调用路径完全不变。
