# M3-002 Completion Report

> 完成日期：2026-06-27  
> 任务：agent.presentation 收敛 + 前端废弃 stage.* UI 隐藏

---

## 改动摘要

### 后端

| 文件 | 内容 |
|------|------|
| `graph/state.py` | 新增 `executor_outline_done` |
| `graph/graph.py` | `executor_research → executor_outline → END`；`interrupt_before=["planner","executor_outline"]` |
| `graph/nodes.py` | 新增 `executor_outline_node` |
| `graph/runner.py` | `_invoke_until_research_segment_done`；`run_executor_outline_graph` |
| `graph/integration.py` | `run_executor_outline_if_enabled` |
| `services/pipeline/outline.py` | `execute_outline_step(..., emit_events)` + presentation/plan.step |
| `nodes/pipeline_nodes.py` | `OutlineNode` LangGraph 双路径 |
| `orchestrator.py` | LangGraph 开启时跳过重复 `outline_ready` presentation |

### 前端

| 文件 | 内容 |
|------|------|
| `agentTimelineAdapter.ts` | `hasAgentEvents` 时禁用 legacy stage/tool 合成与 planSteps 兜底 |
| `agentTimelineAdapter.test.ts` | 新增/更新 legacy 禁用场景单测 |
| 删除 `BriefSummaryGuide.tsx` + `.module.css` | 已无引用 |

### 测试

| 文件 | 内容 |
|------|------|
| `test_langgraph_executor_outline.py` | 5 用例（presentation / 幂等 / runner） |

---

## 测试结果

- pytest langgraph 全量：**21/21 passed**
- vitest `agentTimelineAdapter` + `streamMessage`：**13/13 passed**
- ruff/mypy：修改文件无新增阻塞项（orchestrator 预存在项未触碰）

---

## 已知限制

- Verifier replan 留 M4
- `workflowArtifactRefresh.test.ts` 存在预存在 TS/lint 问题（非本任务引入）
- MemorySaver 进程内限制与 M2 相同
