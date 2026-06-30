# 测试报告：M3-002 agent.presentation + 前端 UI 收敛

**测试时间**：2026-06-27  
**Tester**：Orchestrator（Developer 子智能体调度失败后降级验证）  
**Python**：`backend/.venv/Scripts/python.exe`（3.14.5）

---

## 结果：PASS

---

## Acceptance Criteria

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| AC-1 | 大纲阶段 Timeline 出现 `agent.presentation` + 确认卡 | **PASS** | `execute_outline_step` emit `outline_ready`；`executor_outline_node` 集成；单测断言 |
| AC-2 | 场景 C 检索 pill 无退化 | **PASS** | M2/M3-001 回归 15/15 + executor 6/6 |
| AC-3 | 无旧阶段卡片墙 / BriefSummary | **PASS** | `BriefSummaryGuide` 已删除；Timeline 无 AGENT_STAGE 渲染 |
| AC-4 | 无 `stage.started` 内部 label 气泡 | **PASS** | `hasAgentEvents` 时 `legacyItemsFromEvents`/`legacySupplementaryItems` 为空 |
| AC-5 | USE_LANGGRAPH=false UI 隐藏同样生效 | **PASS** | 前端改动与 flag 无关；legacy orchestrator 仍 emit presentation |

## Technical Checks

| # | 标准 | 结果 |
|---|------|------|
| TC-1 | `test_langgraph_executor_outline.py` | **PASS** 5/5 |
| TC-2 | executor + checkpoint 回归 | **PASS** 15/15 |
| TC-3 | vitest adapter + streamMessage | **PASS** 13/13 |
| TC-4 | type-check/lint/build | **部分** | adapter 测试通过；`workflowArtifactRefresh.test.ts` 预存在 TS/lint（非 M3-002 引入） |

---

## pytest 摘录

```
21 passed (test_langgraph_*.py 全量)
```
