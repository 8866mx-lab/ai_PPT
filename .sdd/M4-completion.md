# M4 Completion — Verifier + 修复 Replan

> 完成日期：2026-06-28

## 改动摘要

- 新增 `backend/src/workflow/graph/verifier.py`：research/outline artifact 校验
- 图结构：`executor_research → verifier_research → (repair|continue) → executor_outline → verifier_outline → END`
- 新增节点：`verifier_research_node`、`verifier_outline_node`、`planner_repair_research_node`、`planner_repair_outline_node`
- 失败时 emit `agent.verify.issue` + 修复子计划 `agent.plan`（每阶段最多 1 次 repair，之后 degrade 继续）
- 幻灯片 HTML 校验失败时 `slide_service` 已有 `emit_agent_verify_issue`（保持）
- 右栏 `html_code` 门禁：`previewPanel.ts` + `WorkspacePage` 已落地（M3 前已有）

## 测试

- `test_langgraph_verifier.py`：6/6
- langgraph 全量：27/27
