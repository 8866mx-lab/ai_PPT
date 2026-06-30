# 测试报告：Bugfix 新建任务残留文案 / 澄清后卡住 / SSE 误重连

**测试时间**：2026-06-27 21:15
**Tester Agent ID**：tester
**修复报告**：`.sdd/bug_fix/20260627-2015-new-task-stale-stream-sse.md`

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| A | 新建/切换任务时 streamMessage/workflowEvents 从 store 清空，INIT 任务 Timeline 为空 | PASS | `loadWorkspace` 入口清空流式状态；`reset`/`handleNewTask` 全量重置；`streamMessageFromSnapshot` 对 INIT 返回空；单测覆盖 |
| B | stage.started 内部 label 不进入 streamMessage | PASS | `streamMessageFromWorkflowEvent` 对 `stage.started` 保留 previous，并过滤 `isInternalStageLabel`；单测 `does not promote stage.started label` |
| C | 「需求已确认」不作为唯一 Timeline narration；研究阶段有「正在规划资料收集…」 | PASS | `isGateOnlyStreamMessage` 过滤快照/legacy streamMessage；`appendResearchWaitingNarration` 注入「正在规划资料收集步骤，请稍候…」；单测 `shows research waiting narration after clarify` |
| D | SSE disconnect 主动关闭不触发 onReconnecting | PASS | `streamService.ts` cleanup 先设 `closed=true`、置 `source.onerror=null` 再 `close()`；`onerror` 首行 `if (closed) return`（无专用单测，代码审查通过） |
| E | 澄清提交后后端立即 emit planner narration | PASS | `confirmation_service.py` 在 `submit_clarification`/`confirm_requirements` 成功后调用 `_emit_post_clarify_narration` → `emit_agent_narration(role=planner)`（静态验证；本机无可用 Python，未跑 pytest） |
| F | 前端自动化测试全绿（`npm run test -- --run`） | PASS | 11 files / 41 tests 全部通过 |

## 证据详情

### A — Store 清空与 INIT 空 Timeline

**`loadWorkspace` 切换任务时立即清空流式状态**（`useWorkspaceStore.ts:277-293`）：

- `streamTaskId: taskId`
- `streamMessage: ''`
- `workflowEvents: []`
- `lastEventSequence: 0`
- 同步清空 `planSteps`、`evidence`、`outlinePages`、`slides` 等工件

**`reset()` / 新建任务**（`useWorkspaceStore.ts:119-143`，`WorkspacePage.tsx:142-148`）：

- `handleNewTask` 在 `navigate` 前调用 `reset()`，清空全部流式字段含 `streamTaskId`

**跨任务 SSE 丢弃**（`useWorkspaceStore.ts:176`，`357-358`）：

- `ingestWorkflowEvent` / `handleStreamEvent` 在 `event.taskId !== streamTaskId` 时直接 return

**INIT Timeline 为空**（`streamMessage.ts:48-49` + 单测）：

```ts
if (stage === 'INIT') return ''
```

单测 `returns empty streamMessage for INIT snapshot` 验证即使 `stage_progress.message` 为「证据材料已就绪」也返回 `''`。

**切换任务 seq 重置**（`WorkspacePage.tsx:50`）：`lastSeqRef.current = 0`。

### B — stage.started 内部 label 过滤

`streamMessage.ts:20-29`：

- `publicPayload.message` 若匹配 `INTERNAL_STAGE_LABEL`（`/^开始 [A-Z][A-Z0-9_]+$/`）则 `return previous`
- `event.type === 'stage.started'` 时 `return previous`

单测 `streamMessage.test.ts:15-32`：`label: '开始 EVIDENCE_READY'` → `next === ''`。

`agentTimelineAdapter.test.ts:80-105`：`stage.started` 内部 label 不出现在 Timeline narration。

### C — 门禁文案与规划进行中 narration

**快照 / streamMessage 过滤门禁短文案**（`streamMessage.ts:6-10,16-18,52`）：

- `GATE_STATUS_MESSAGES` 含「需求已确认」
- `streamMessageFromSnapshot` 对 gate-only message 返回 `''`

**Timeline adapter**（`agentTimelineAdapter.ts:165-169,252-256,312-333`）：

- legacy streamMessage fallback 跳过 `isGateOnlyStreamMessage`
- `appendResearchWaitingNarration` 在 `REQUIREMENT_CONFIRMED` / `RESEARCH_PLANNED` / `RESEARCHING` 且无 plan/narration 时插入 `正在规划资料收集步骤，请稍候…`

单测 `agentTimelineAdapter.test.ts:135-148`：

- `streamMessage: '需求已确认'` + `currentStage: 'REQUIREMENT_CONFIRMED'` → 含「规划资料」，不含 `text === '需求已确认'`

**补充**：后端当前未 emit `stage.progress` 类型事件（`EVENT_STAGE_PROGRESS` 仅定义未使用），门禁文案主要来自 snapshot `stage_progress.message`，已被前端过滤；澄清后 planner narration 由标准 E 覆盖。

### D — 主动关闭 SSE 不触发重连 toast

`streamService.ts:69-77`（`onerror`）：

```ts
if (closed) return
// ...
if (!closed) {
  options?.onReconnecting?.()
```

`streamService.ts:90-97`（cleanup / disconnect）：

```ts
closed = true
if (reconnectTimer) clearTimeout(reconnectTimer)
if (source) {
  source.onerror = null  // 移除 handler，避免 close() 触发误报
  source.close()
}
```

`WorkspacePage.tsx:114-117`：effect cleanup 调用 `disconnect()`，不单独触发 `onReconnecting`。

### E — 澄清后后端 planner narration

`confirmation_service.py:28-36`：

```python
async def _emit_post_clarify_narration(task_id: str) -> None:
    await emit_agent_narration(
        task_id,
        role="planner",
        text="需求已确认，正在为你规划资料收集与大纲结构，请稍候…",
        stage=TaskStage.REQUIREMENT_CONFIRMED.value,
    )
```

调用点：`submit_clarification` L72（transition 成功后、`schedule_advance` 前）；`confirm_requirements` L107。

`agent_timeline.py:34-53`：`emit_agent_narration` → `emit_event_by_task_id(EVENT_AGENT_NARRATION)` 持久化并 SSE 广播。

### F — 前端自动化测试

```
> vitest run --run

 Test Files  11 passed (11)
      Tests  41 passed (41)
   Duration  4.59s
```

相关新增/更新用例：

- `src/test/streamMessage.test.ts` — 6 tests
- `src/test/agentTimelineAdapter.test.ts` — 含 `shows research waiting narration after clarify`

## 后端 pytest

**未执行（环境）**：本机 `python`/`python3` 仅为 Windows Store 占位（exit 9009），无项目 `.venv`。标准 E 以静态代码审查判定 PASS；建议门禁环境补跑 `cd backend && PYTHONPATH=.. python -m pytest tests -q`。

## 超出范围发现（不影响当前任务判定）

| # | 问题 | 所属模块 | 建议处理方式 |
|---|------|---------|------------|
| 1 | `legacyItemsFromEvents` 对 `stage.progress` 事件未过滤 `isGateOnlyStreamMessage`（若未来后端开始 emit 该类型事件，可能短暂显示「需求已确认」） | `agentTimelineAdapter.ts:206-217` | 可选加固；当前后端未 emit `stage.progress`，实测路径已由 snapshot 过滤 + planner narration 覆盖 |
| 2 | `streamService` 主动关闭防误重连无单元测试 | `streamService.ts` | 可补充 vitest mock EventSource 用例 |
| 3 | `confirmation_service` post-clarify narration 无 pytest | `backend/tests` | 门禁环境补充集成测试 |

## 总体结论

**PASS** — 六条验收标准均满足：任务切换清空流式 store、内部 stage label 过滤、澄清后规划 narration（前端 fallback + 后端 emit）、SSE 主动关闭不误重连、前端 41 项测试全绿。后端 narration 逻辑经代码审查确认，pytest 因本机无 Python 运行时未执行，不阻塞本 bugfix 判定。
