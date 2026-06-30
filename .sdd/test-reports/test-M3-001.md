# 测试报告：M3-001 Executor LangGraph 环骨架 + 检索阶段事件收敛

**测试时间**：2026-06-28  
**Tester Agent ID**：cursor-tester-subagent  
**Python 运行时**：`backend/.venv/Scripts/python.exe`（Python 3.14.5，`PYTHONPATH=..`）

---

## 结果：PASS

---

## 验收标准逐条验证

### Acceptance Criteria（规格 §3）

| # | 标准 | 结果 | 证据 |
|---|------|------|------|
| AC-1 | Executor 事件来源收敛：`USE_LANGGRAPH=true` 时 `agent.search` / `agent.read` / `agent.summary` 由 graph executor 路径产生；无 planner+executor 重复 plan 卡或 search pill | **PASS** | `planner_node`（`nodes.py:94-100`）emit `agent.plan`；`execute_research_step`（`executor.py`）仅 emit executor 事件；`ResearchNode.run`（`pipeline_nodes.py:132-150`）LangGraph 开启时 `ran=True` 后跳过 `run_research_pipeline`；`test_no_duplicate_events_langgraph_on` 断言 `emit_plan_calls==1` 且 `emit_search_calls==1` |
| AC-2 | 检索跳过路径：`research_mode=skip` 或 `SEARCH_API_KEY` 缺失时 emit `agent.narration role=executor` 说明跳过，不 emit `agent.search`；证据仍落盘 | **PASS** | `execute_research_step`（`executor.py:66-95`）`search_skipped` 分支 emit narration + `save_artifact`；`test_executor_skips_search_when_unavailable` 断言 `skipped=True`、`narration` 在、`search` 不在 |
| AC-3 | `USE_LANGGRAPH=false` 零回归；`test_langgraph_*.py` 原有用例全部 pass | **PASS** | `ResearchNode` else 分支仍调用 `run_research_pipeline`（`pipeline_nodes.py:147-150`）；`research.py` 未改动；M2 回归 10/10 通过；`test_executor_skipped_when_langgraph_disabled` 断言 integration 返回 `False` |
| AC-4 | 幂等：重复调用 executor 段不二次 emit 已完成检索的 search/read 事件 | **PASS** | `executor_research_node`（`nodes.py:126-128`）检查 `executor_research_done`；`runner.py:38-43` / `77-82` checkpoint 幂等；`test_executor_research_idempotent` 断言 `execute_research_step` 未被调用 |

### Technical Checks（规格 §4）

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| TC-1 | `pytest test_langgraph_executor.py -v` 全部 pass（≥5 用例） | **PASS** | 6/6 通过 |
| TC-2 | `pytest test_langgraph_checkpoint.py test_langgraph_integration.py test_langgraph_graph.py -v` 无回归 | **PASS** | 10/10 通过 |
| TC-3 | `ruff check` 规格列出的文件 — 无新增错误 | **PASS** | `src/workflow/graph`、`research.py`、`pipeline_nodes.py`：All checks passed |
| TC-4 | `mypy` 规格列出的路径 — 无新增类型错误 | **PASS** | `src/workflow/graph`（7 文件）：0 错误；`research.py` 单独：0 错误。合并命令因 mypy 跟随 import 链展开到 `pipeline_nodes.py` 等预存在错误（27 个，与 M2-002 报告一致），非本任务新增 |
| TC-5 | `search_adapter` 保持 `trust_env=False` | **PASS** | `search_adapter.py:43`；`executor.py` 经 `search_adapter.web_search` 调用 |
| TC-6 | 无硬编码 API Key；真实 Key 不进 docs/.sdd | **PASS** | 修改文件与 `.sdd/` 无密钥模式匹配 |
| TC-7 | （可选）SSE 冒烟 | **跳过** | 规格标注可选；pytest 已覆盖事件收敛契约 |

---

## 代码审查摘要

### 图结构与节点

| 检查项 | 结果 | 位置 |
|--------|------|------|
| 图流程 `coordinator → (await_user\|planner) → executor_research → END` | ✓ | `graph.py:22-43` |
| `interrupt_before=["planner"]` 澄清语义保留 | ✓ | `graph.py:43` |
| `planner_node` 收敛 `agent.plan` + `steps_raw` 写入 metadata | ✓ | `nodes.py:43-116` |
| `executor_research_node` 调用 `execute_research_step` | ✓ | `nodes.py:119-161` |
| `TaskGraphState` 扩展 `executor_research_done`、`active_step_index` | ✓ | `state.py:18-22` |

### 双路径守护

| 路径 | 行为 | 验证 |
|------|------|------|
| `USE_LANGGRAPH=true` | `ResearchNode` → `run_executor_research_if_enabled` → graph runner；成功则从 artifact 读取，**不**调用 `run_research_pipeline` | `pipeline_nodes.py:132-146` |
| `USE_LANGGRAPH=false` | `run_executor_research_if_enabled` 立即 `return False` → `run_research_pipeline` 原路径 | `integration.py:91-92`、`pipeline_nodes.py:147-150` |

### 文件变更一致性（规格 §5）

| 文件 | 状态 |
|------|------|
| `graph/executor.py` | ✓ 新增 |
| `graph/state.py`、`graph.py`、`nodes.py`、`runner.py`、`integration.py` | ✓ 已修改 |
| `nodes/pipeline_nodes.py` | ✓ 已修改（ResearchNode 双路径） |
| `tests/test_langgraph_executor.py` | ✓ 新增（6 用例） |
| `tests/test_langgraph_checkpoint.py` | ✓ 已修改（executor mock helper） |
| `services/pipeline/research.py` | 未修改（legacy 路径完整保留；双路径守护在 `ResearchNode` 层实现，满足 AC） |
| `orchestrator.py`、`frontend/**` | ✓ 未改动 |

---

## pytest 命令输出摘录

```
tests/test_langgraph_executor.py::test_executor_emits_search_read_summary PASSED
tests/test_langgraph_executor.py::test_executor_skips_search_when_unavailable PASSED
tests/test_langgraph_executor.py::test_planner_emits_plan_not_executor PASSED
tests/test_langgraph_executor.py::test_no_duplicate_events_langgraph_on PASSED
tests/test_langgraph_executor.py::test_executor_skipped_when_langgraph_disabled PASSED
tests/test_langgraph_executor.py::test_executor_research_idempotent PASSED
============================== 6 passed in 0.57s ===============================

tests/test_langgraph_checkpoint.py — 4 passed
tests/test_langgraph_integration.py — 4 passed
tests/test_langgraph_graph.py — 2 passed
============================== 10 passed in 0.61s ===============================
```

---

## 超出范围发现（不影响当前任务判定）

| # | 问题 | 所属模块 | 建议处理方式 |
|---|------|---------|------------|
| 1 | `research.py` 与 `executor.py` 存在大量重复逻辑，规格 Step 7 建议抽取共享 `execute_research_step` 委托，当前以 `ResearchNode` 分支隔离实现，功能正确但维护成本较高 | `research.py` / `executor.py` | 后续重构任务可选合并，非 M3-001 阻塞项 |
| 2 | M2-002 已记录的 `_emit_post_clarify_narration` 与 `planner_node` 双 planner 旁白冗余风险仍存在 | `confirmation_service.py` | 后续 M3/M4 任务评估是否跳过或合并 |
| 3 | mypy 合并命令跟随 import 链在 `pipeline_nodes.py`、`orchestrator.py` 等报 27 个预存在类型错误 | 多模块 | 独立 type-cleanup 任务 |
