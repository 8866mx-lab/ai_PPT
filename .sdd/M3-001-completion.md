# M3-001 完成报告

## 任务概述
实现 Executor LangGraph 环骨架 + 检索阶段 agent.* 事件收敛

## 完成时间
2026-06-27

## 实现内容

### 1. 扩展 TaskGraphState（state.py）
- 新增字段：`executor_research_done`, `active_step_index`
- `plan_id` 和 `metadata` 字段已在 M2 存在，本任务复用

### 2. 新增 executor.py
- 实现 `execute_research_step()` 函数
- 从 `research.py` 抽取核心执行逻辑
- 仅 emit executor 角色事件：
  - `agent.narration` (role=executor)
  - `agent.search`, `agent.read`, `agent.summary`
  - `agent.plan.step` 状态更新
- **不** emit planner 事件（`agent.plan`）

### 3. 扩展图结构（graph.py）
- 图流程：`coordinator → (await_user|planner) → executor_research → END`
- 重命名为 `build_coordinator_planner_executor_graph`
- 保留 `build_coordinator_planner_graph` 别名兼容性
- 保持 `interrupt_before=["planner"]` 澄清语义

### 4. planner_node 收敛计划事件（nodes.py）
- 现在由 planner_node 负责：
  - 调用 `agent_service._stage_planning()`
  - 保存 plan steps
  - emit `agent.plan` 卡片
  - 将 `steps_raw` 存入 state.metadata 供 executor 使用
- LangGraph 开启时，research.py 不再重复 emit planner 事件

### 5. 新增 executor_research_node（nodes.py）
- 幂等性保护：`executor_research_done=True` 时跳过
- 从 state 获取 `plan_id`, `steps_raw`
- 调用 `execute_research_step()` 执行检索
- 将结果写回 state

### 6. 扩展 runner.py
- `run_coordinator_planner_graph`: 幂等性检查改为 `executor_research_done`
- `resume_coordinator_planner_graph`: 同样检查 `executor_research_done`
- 确保 resume 流程完整执行 planner → executor

### 7. 集成 integration.py
- `run_coordinator_planner_if_enabled`: 返回逻辑包含 `executor_research_done`
- `resume_coordinator_planner_if_enabled`: 检查 `executor_research_done`
- 新增 `run_executor_research_if_enabled`: 供 ResearchNode 调用

### 8. ResearchNode 双路径（pipeline_nodes.py）
- LangGraph 开启：调用 `run_executor_research_if_enabled`，从 artifact 读取结果
- LangGraph 关闭：保持原有 `run_research_pipeline` 调用
- 零回归保证

### 9. 新增测试（test_langgraph_executor.py）
- 6 个测试用例全部通过：
  1. `test_executor_emits_search_read_summary` - executor emit 事件验证
  2. `test_executor_skips_search_when_unavailable` - 跳过检索场景
  3. `test_planner_emits_plan_not_executor` - planner emit agent.plan
  4. `test_no_duplicate_events_langgraph_on` - 无重复事件
  5. `test_executor_skipped_when_langgraph_disabled` - flag 关闭场景
  6. `test_executor_research_idempotent` - 幂等性验证

### 10. M2 回归测试修复（test_langgraph_checkpoint.py）
- 新增 `_mock_executor_research()` helper
- 在 `test_resume_after_clarify_runs_planner` 中 mock executor
- 在 `test_resume_idempotent` 中 mock executor
- M2 全部 10 个测试通过

## 测试结果

### 新增测试
```
backend/tests/test_langgraph_executor.py::test_executor_emits_search_read_summary PASSED
backend/tests/test_langgraph_executor.py::test_executor_skips_search_when_unavailable PASSED
backend/tests/test_langgraph_executor.py::test_planner_emits_plan_not_executor PASSED
backend/tests/test_langgraph_executor.py::test_no_duplicate_events_langgraph_on PASSED
backend/tests/test_langgraph_executor.py::test_executor_skipped_when_langgraph_disabled PASSED
backend/tests/test_langgraph_executor.py::test_executor_research_idempotent PASSED
```
**6/6 通过**

### M2 回归测试
```
backend/tests/test_langgraph_checkpoint.py - 4/4 通过
backend/tests/test_langgraph_integration.py - 4/4 通过
backend/tests/test_langgraph_graph.py - 2/2 通过
```
**10/10 通过**

### 质量门禁
- **ruff**: 7 个问题已自动修复，无剩余错误
- **mypy**: 无类型错误

## 关键约束验证

✅ `USE_LANGGRAPH=false` 零回归（ResearchNode 双路径保护）
✅ httpx `trust_env=False` 保持（executor.py 复用 search_adapter）
✅ 未修改 frontend/**
✅ 未修改 tasks.json T-001~T-014
✅ 所有 pytest/ruff/mypy 验证通过

## 修改文件列表

### 新增文件
- `backend/src/workflow/graph/executor.py` - Executor 执行逻辑
- `backend/tests/test_langgraph_executor.py` - Executor 测试（6 用例）

### 修改文件
- `backend/src/workflow/graph/state.py` - 扩展 state 字段
- `backend/src/workflow/graph/graph.py` - 图结构扩展
- `backend/src/workflow/graph/nodes.py` - planner + executor 节点
- `backend/src/workflow/graph/runner.py` - 幂等性和执行逻辑
- `backend/src/workflow/graph/integration.py` - 集成钩子
- `backend/src/workflow/nodes/pipeline_nodes.py` - ResearchNode 双路径
- `backend/tests/test_langgraph_checkpoint.py` - M2 回归测试修复

### 未修改
- `backend/src/services/pipeline/research.py` - 保持为 legacy API
- `backend/src/workflow/orchestrator.py` - M5 前不删主路径
- `frontend/**` - 无前端改动

## 已知限制

1. **MemorySaver 进程内限制**：与 M2 相同，checkpoint 在进程重启后丢失（可接受，持久 checkpointer 留后续评估）
2. **Verifier / replan 未实现**：按规格明确不在 M3-001 范围，留 M4
3. **agent.presentation 未实现**：大纲阶段，留 M3-002

## 经验更新

无新增陷阱。M2 经验（langgraph 依赖安装、resume 语义、checkpoint 幂等性）继续适用。

## 后续工作

- **M3-002**: Outline LangGraph 节点 + presentation 事件
- **M4**: Verifier 节点 + replan 循环
- **M5**: 下线 orchestrator.py 主路径
