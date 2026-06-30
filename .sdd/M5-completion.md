# M5 Completion — LangGraph 主路径切换

> 完成日期：2026-06-28

## 改动摘要

- `USE_LANGGRAPH=true` 为默认主路径（`.env.example` 注释更新）
- `schedule_advance`：LangGraph 开启时记录 primary mode 日志；WorkflowNode 仍驱动门禁与后续 slide 生成
- `confirmation_service._emit_post_clarify_narration`：LangGraph 开启时跳过，避免与 `planner_node` 重复旁白
- `USE_LANGGRAPH=false`：完整回退 orchestrator + legacy pipeline（零回归测试保留）

## 说明

- orchestrator 未删除：slide 生成、主题门禁、取消/暂停等仍经 `advance_once` + WorkflowNode
- C→P→E→V 前半段（澄清后 research/outline）由 LangGraph checkpoint 驱动
- 持久 checkpointer / 完全替换 orchestrator 留后续版本
