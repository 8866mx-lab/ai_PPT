# 测试报告：Bugfix 澄清卡片提交后无响应

**测试时间**：2026-06-27 21:42
**Tester Agent ID**：tester
**修复报告**：`.sdd/bug_fix/20260627-2200-clarify-submit-no-response.md`

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| A | 根因不是 LLM API（DB pool + research transition stale snapshot） | PASS | 代码审查确认：`run_research_pipeline` 经 `_emit_status` → `transition_task_by_id` 在独立 session 将阶段推进至 `EVIDENCE_READY`；未 refresh 时 orchestrator 内 snapshot 仍为 `REQUIREMENT_CONFIRMED`，`_commit_node_output` 再次 `→ EVIDENCE_READY` 触发 `RESEARCH_SKIP_REQUIRED`（`transitions.py:217-228`）。连接池由 `pool_size=5/max_overflow=10` 扩至 `10/20`（`session.py:40-41`）。异常在 commit 层被捕获并写入 `FAILED_RETRYABLE`，与 LLM 调用失败路径无关 |
| B | `FAILED_RETRYABLE` 时 `ConfirmationCard` 会渲染 | PASS | `shouldShowControlCard('FAILED_RETRYABLE', null)` 返回 `true`（`stageMapping.ts:104`）；`TaskStream` 以 `showControlCard` 挂载卡片，不再要求 `confirmationKind` 非空（`TaskStream.tsx:127,436-444`）；`ConfirmationCard` 在 `stage === 'FAILED_RETRYABLE'` 渲染「生成失败」+ 重试按钮（`ConfirmationCard.tsx:111-131`） |
| C | `shouldShowControlCard` 测试通过 | PASS | `stageMapping.test.ts` 用例 `shows control card on failed retryable without confirmation kind` 断言 `FAILED_RETRYABLE`+`null` → `true`，`CLARIFYING`+`clarification` → `true`，`EVIDENCE_READY`+`null` → `false` |
| D | `npm run test -- --run` 全绿 | PASS | 11 files / 42 tests 全部通过（2026-06-27 21:41 执行） |

## 证据详情

### A — 根因：stale snapshot + 连接池，非 LLM API

**Research 管道在独立 session 中提前推进阶段**（`research.py:76,114-121,129,151`）：

- `_emit_status` 内部调用 `transition_task_by_id`（`agent_service.py:87`），每次使用 `async_session_maker()` 新 session（`service.py:247-250`）
- 检索完成或跳过后，任务已在 DB 中为 `EVIDENCE_READY`

**Orchestrator commit 前 refresh**（`orchestrator.py:180-183`）：

```python
# Node may have advanced stage via transition_task_by_id in a separate session.
task_row = await session.get(Task, task_id)
if task_row is not None:
    await session.refresh(task_row)
```

refresh 后 `from_stage == to_stage == EVIDENCE_READY` 为幂等（`transitions.py:147-148`），避免 `REQUIREMENT_CONFIRMED → EVIDENCE_READY` 误触守卫。

**Commit 失败写入 `FAILED_RETRYABLE`**（`orchestrator.py:398-418`）：

- `_commit_node_output` 异常被外层 `except` 捕获
- `transition_task(..., TaskStage.FAILED_RETRYABLE, last_error=err, increment_retry=True)`
- 发出 `EVENT_STAGE_FAILED` 并 `commit`

**连接池扩容**（`session.py:35-42`）：`pool_size=10`, `max_overflow=20`, `pool_timeout=60`。

### B — 失败态展示 ConfirmationCard

| 层级 | 位置 | 行为 |
|------|------|------|
| 工具函数 | `stageMapping.ts:99-105` | `FAILED_RETRYABLE` / `PAUSED` 恒为 `true` |
| 容器 | `TaskStream.tsx:127,436` | `{taskId && showControlCard ? <ConfirmationCard … /> : null}` |
| 卡片 | `ConfirmationCard.tsx:111-131` | 标题「生成失败」、错误文案、`重试` / `取消任务` |

修复前：`confirmationKindFromSnapshot` 在 `FAILED_RETRYABLE` 返回 `null`，且 `TaskStream` 条件为 `confirmationKind && …`，导致失败卡永不挂载（与修复报告一致）。

### C — 单测

`src/test/stageMapping.test.ts:60-64`：

```ts
it('shows control card on failed retryable without confirmation kind', () => {
  expect(shouldShowControlCard('FAILED_RETRYABLE', null)).toBe(true)
  expect(shouldShowControlCard('CLARIFYING', 'clarification')).toBe(true)
  expect(shouldShowControlCard('EVIDENCE_READY', null)).toBe(false)
})
```

### D — 前端测试命令输出

```
 RUN  v3.2.6 .../frontend

 ✓ src/test/workflowEventUtils.test.ts (3 tests)
 ✓ src/test/clarificationDisplay.test.ts (5 tests)
 ✓ src/test/agentStageCards.test.ts (5 tests)
 ✓ src/test/stageMapping.test.ts (7 tests)
 ✓ src/test/agentTimelineAdapter.test.ts (5 tests)
 ✓ src/test/previewPanel.test.ts (4 tests)
 ✓ src/test/useClarifyAutoSubmit.test.ts (2 tests)
 ✓ src/test/streamMessage.test.ts (6 tests)
 ✓ src/test/clarifyTraceStream.test.ts (2 tests)
 ✓ src/test/snapshotMapper.test.ts (1 test)
 ✓ src/test/pageStatus.test.ts (2 tests)

 Test Files  11 passed (11)
      Tests  42 passed (42)
```

## 代码质量抽检

| 检查项 | 结果 |
|--------|------|
| 修改文件存在且语法合理 | PASS |
| 硬编码密钥 / TODO / FIXME | 未发现（`orchestrator.py`, `session.py`, `stageMapping.ts`, `TaskStream.tsx`） |
| 导入路径 | 正常 |

## 超出范围发现（不影响当前任务判定）

| # | 问题 | 所属模块 | 建议处理方式 |
|---|------|---------|------------|
| 1 | 后端 orchestrator commit/refresh 路径无 pytest 覆盖 | `backend/tests` | 可选补充集成测试，验证 research 后 stale snapshot 不再导致静默失败 |
| 2 | `FAILED_RETRYABLE` UI 渲染无组件级单测 | `frontend` | 当前由 `shouldShowControlCard` + 静态链路覆盖；可选增加 `ConfirmationCard` 快照测试 |

## 结论

**PASS** — 四条验收标准均满足：根因定位为 DB 连接池与 research 阶段 stale snapshot 竞态（非 LLM API 主因）；后端 refresh + `FAILED_RETRYABLE` 落盘；前端 `shouldShowControlCard` 与 `TaskStream` 修复失败卡不展示问题；前端 42 项自动化测试全绿。
