# 测试报告：Bugfix 澄清默认文案 + 大纲不可见

**测试时间**：2026-06-27 22:02
**Tester Agent ID**：tester
**修复报告**：`.sdd/bug_fix/20260627-2200-clarify-default-copy-outline-missing.md`

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| A | `submitMode` `skip_defaults` / `auto_timeout` 写入 `stage_progress` | PASS | 后端 `submit_clarification` 将 `clarification_submit_mode: submit_mode` 写入 patch（`confirmation_service.py:62-67`）；`confirm_requirements`（全部跳过）写入 `skip_defaults`（`:109-110`）；API 接受 `submitMode` 别名（`confirmation.py:14`、`tasks.py:611`）；前端 `submitClarification` 传 `auto_timeout`（`ConfirmationCard.tsx:181`、`workflowService.ts:42-47`） |
| B | `ClarificationHistory` 默认路径不显示误导 `introMessage` | PASS | `isSystemDefaultPath = submitMode !== 'manual'`（`ClarificationHistory.tsx:50-51`）；`introMessage` 仅在 `!isSystemDefaultPath` 时渲染（`:89-91`）；默认路径标题/说明由 `clarificationHistoryTitle` / `clarificationHistoryNote` 提供（`:87-88`）；`ClarificationWizard` 使用 `showAsSystemDefaults` 灰色 `pillDefault` 样式（`:100`、`ClarificationWizard.tsx:53-65`） |
| C | `showOutlineEditor` 不依赖 `pages.length>0` 才挂载 | PASS | `showOutlineEditor = confirmationKind === 'outline'`（`TaskStream.tsx:121`），无 `outlinePages.length` 条件；`renderOutlineEditor` 在 `outlinePages.length === 0` 时仍渲染「大纲 · 待确认」加载空态 + 重试按钮（`:345-356`）；大纲确认卡与编辑器独立挂载（`:468`、`:470-478`） |
| D | SSE / snapshot 触发 outline refresh | PASS | `applySnapshot`：`awaiting_outline_confirm` 时调用 `refreshWorkflowArtifacts`（`useWorkspaceStore.ts:176-178`）；`ingestWorkflowEvent`：`artifact.created` / `stage.completed` / `confirmation.required(outline_confirm)` / `agent.presentation(outline_ready)` / `agent.plan*` / `stage.progress` 均触发（`:229-252`）；`WorkspacePage` SSE 回调对 `stage.completed` 等再刷工件（`:97-104`）；`TaskStream` 在 outline 阶段且 `outlinePages` 为空时主动 refresh（`:130-134`） |
| E | vitest 43 passed | PASS | `npm run test -- --run`：11 files / 43 tests 全绿（2026-06-27 22:01:39 本地执行）；含 `clarificationDisplay.test.ts` 对 `skip_defaults` 标题/说明/`resolveClarificationSubmitMode` 的断言 |

## 证据详情

### A — submitMode 落盘

```62:67:Projects_Repo/1/backend/src/services/confirmation_service.py
        stage_progress_patch={
            "awaiting_clarification": False,
            "message": "需求已确认",
            "clarification_submitted": True,
            "clarification_submit_mode": submit_mode,
        },
```

```105:111:Projects_Repo/1/backend/src/services/confirmation_service.py
        stage_progress_patch={
            "awaiting_clarification": False,
            "message": "需求已确认",
            "clarification_submitted": True,
            "clarification_skipped": True,
            "clarification_submit_mode": "skip_defaults",
        },
```

### B — 默认路径文案与 intro 隐藏

```87:101:Projects_Repo/1/frontend/src/components/ClarificationHistory.tsx
      <div className={styles.guideDoneLabel}>{clarificationHistoryTitle(submitMode)}</div>
      {historyNote ? <p className={styles.historyNote}>{historyNote}</p> : null}
      {!isSystemDefaultPath && form.introMessage?.trim() ? (
        <div className={styles.introBubble}>{form.introMessage.trim()}</div>
      ) : null}
      ...
      <ClarificationWizard
        ...
        showAsSystemDefaults={isSystemDefaultPath}
      />
```

### C — 大纲编辑器 gate 解除

```121:134:Projects_Repo/1/frontend/src/components/TaskStream.tsx
  const showOutlineEditor = confirmationKind === 'outline'
  ...
  useEffect(() => {
    if (!taskId || confirmationKind !== 'outline') return
    if (outlinePages.length > 0) return
    void refreshWorkflowArtifacts(taskId)
  }, [taskId, confirmationKind, outlinePages.length, refreshWorkflowArtifacts])
```

### D — 多路径 outline 刷新

- Snapshot：`useWorkspaceStore.ts:176-178`
- SSE 事件：`useWorkspaceStore.ts:229-252`、`WorkspacePage.tsx:97-104`
- 空大纲主动拉取：`TaskStream.tsx:130-134`
- `refreshWorkflowArtifacts` 并发拉取 `getOutline` 并更新 `outlinePages`（`useWorkspaceStore.ts:285-295`）

### E — 测试输出摘要

```
Test Files  11 passed (11)
     Tests  43 passed (43)
```

## 代码质量抽检

| 检查项 | 结果 |
|--------|------|
| 修改文件存在且可解析 | PASS |
| 硬编码密钥 / 敏感信息泄露 | 未发现 |
| TODO / FIXME / HACK | 未发现于本次修改文件 |
| 导入路径 | 正常 |

## 超出范围发现（不影响当前任务判定）

| # | 问题 | 所属模块 | 建议处理方式 |
|---|------|---------|------------|
| 1 | 后端 `backend/tests` 无 `clarification_submit_mode` 专项 pytest | 后端测试 | 可选补充集成测试，非本 bugfix 验收项 |
| 2 | `auto_timeout` 路径仅有前端单测对文案函数的覆盖，无端到端联调 | 联调 | 用户门禁手动验证；本 bugfix 验收未要求 E2E |
