# 工作日志

> 由 Orchestrator 维护。记录项目开发、测试、修复和 blocked 状态。

---

## 2026-06-28 — M4–M5 Verifier + LangGraph 主路径

- **M4**：`verifier_research/outline` + `planner_repair_*`；`agent.verify.issue` + 修复 plan
- **M5**：`USE_LANGGRAPH=true` 默认；澄清旁白去重；orchestrator 保留 slide/门禁
- **测试**：langgraph 27/27
- **下一步**：无（C→P→E→V 迁移闭环）；可选持久 checkpointer

---

## 2026-06-27 — M3 Executor 环 + 事件/UI 收敛

- **M3-001**：LangGraph `planner → executor_research`；`execute_research_step` 收敛 search/read/summary；ResearchNode 双路径
- **M3-002**：`executor_outline_node` + `agent.presentation(outline_ready)`；Timeline 禁用 legacy stage.* 合成；删除 `BriefSummaryGuide`
- **测试**：langgraph pytest 21/21；vitest adapter 13/13
- **报告**：`.sdd/M3-001-completion.md`、`.sdd/M3-002-completion.md`、`.sdd/test-reports/test-M3-001.md`、`.sdd/test-reports/test-M3-002.md`
- **下一步**：M4 Verifier 修复 replan

---

## 2026-06-27 — M2-002 LangGraph Clarify Interrupt 恢复

- **M2-002**：`MemorySaver` + `interrupt_before=["planner"]`；`resume_coordinator_planner_graph`；`confirmation_service` 澄清提交后 resume；幂等保护
- **测试**：`test_langgraph_checkpoint.py` 4 passed；langgraph 全量 10/10；Tester PASS
- **报告**：`.sdd/M2-002-completion.md`、`.sdd/test-reports/test-M2-002.md`
- **下一步**：M3 Executor 环 + 搜索/阅读/演示事件收敛

---

## 2026-06-27 — M2 LangGraph 接入 ResearchNode

- **M2**：`graph/integration.py` + `ResearchNode` 在 `USE_LANGGRAPH=true` 时先跑 Coordinator→Planner 图；`planner_node` 发 planner 旁白；`graph/__init__` 懒加载避免未装 langgraph 时拖垮默认路径
- **测试**：`test_langgraph_integration.py` 4 passed；前端 vitest 42 passed
- **下一步**：M2 澄清 interrupt 恢复（LangGraph checkpoint）→ M3 Executor 环

---

## 2026-06-27 — M1 澄清 PRD + M2 LangGraph 起步

- **M1**：`ClarificationGuide` 补齐 PRD §3.2.1 — `introMessage` 引导气泡、15s 倒计时自动提交、`全部跳过` 按钮文案；`useClarifyAutoSubmit` hook + 单测
- **M2**：新增 `backend/src/workflow/graph/`（`state` / `nodes` / `graph` / `runner`），LangGraph Coordinator→Planner 路由骨架；`pyproject.toml` 增加 `langgraph`；`USE_LANGGRAPH=false` 默认
- **验证**：前端 vitest 34 passed；后端 `pytest backend/tests/test_langgraph_graph.py` 需本机 Python 3.11+
- **下一步**：用户门禁验收澄清交互 → M2 将 graph 接入 `schedule_advance`（feature flag）→ M3 Executor 环

---
