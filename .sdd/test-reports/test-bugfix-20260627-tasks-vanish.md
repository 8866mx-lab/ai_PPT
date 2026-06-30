# 测试报告：Bugfix 历史任务消失 / 中栏一直加载中

**测试时间**：2026-06-27 21:32
**Tester Agent ID**：tester
**修复报告**：`.sdd/bug_fix/20260627-2130-tasks-vanish-loading-stuck.md`

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| A | `handleNewTask` 不再在 `addTask` 前 `reset` | PASS | `WorkspacePage.tsx:147-158` 先 `await addTask()`，成功则 `navigate`；失败才 `fetchTasks` / 可选 `loadWorkspace(taskId)`；全程无 `reset()` 调用 |
| B | SSE 不调用全量 `loadWorkspace` | PASS | SSE 回调（`WorkspacePage.tsx:91-104`）仅 `handleStreamEvent`、`refreshWorkflowArtifacts`、`refreshSlides`；`handleStreamEvent` 对 `status`/`slide_ready` 做增量更新（`useWorkspaceStore.ts:398-456`），无 `loadWorkspace` |
| C | `loadWorkspace` 有 `workspaceLoadSeq` 竞态守卫 | PASS | 递增序号（`:286-289`），完成/异常前检查 `workspaceLoadSeq !== seq \|\| streamTaskId !== taskId`（`:335`、`:359`），过期响应丢弃 |
| D | 无 `taskId` 时 TaskStream 显示引导文案非加载中 | PASS | `TaskStream.tsx:386-392` 在 `!taskId` 时早退，文案「选择左侧任务或点击「新建任务」开始」；`WorkspacePage.tsx:210` 传 `taskId={taskId ?? null}`，路由 `/` 不再回落 `activeTaskId` |
| E | 侧栏区分 `tasksError` / 暂无任务 | PASS | `Sidebar.tsx:123-131` 三分支：`tasksLoading`→「加载任务列表…」、`tasksError`→可点击重试、`tasks.length===0`→「暂无任务」；`useTaskStore.ts:24-35` 在失败时写入 `error` |
| F | `npm run test -- --run` 全绿 | PASS | 11 files / 41 tests 全部通过（2026-06-27 21:31:58 本地执行） |

## 证据详情

### A — 新建任务不再先清空 workspace

```147:158:frontend/src/pages/WorkspacePage.tsx
  const handleNewTask = useCallback(async () => {
    const newTask = await addTask()
    if (newTask) {
      navigate(`/workspace/${newTask.id}`)
      return
    }
    message.error('创建任务失败，请确认后端已启动')
    void fetchTasks(searchKeyword || undefined)
    if (taskId) {
      void loadWorkspace(taskId)
    }
  }, [addTask, navigate, fetchTasks, searchKeyword, taskId, loadWorkspace])
```

`reset()` 仍仅在路由无 `taskId`（`:57`）或删除当前任务（`:171`）时调用，符合预期。

### B — SSE 增量刷新

SSE 连接回调未引用 `loadWorkspace` 作为事件处理器；`status` 事件就地 patch `taskDetail`（`useWorkspaceStore.ts:398-426`），`slide_ready` 调用 `refreshSlides`（`:451-456`）。`loadWorkspace` 出现在 effect 依赖数组（`WorkspacePage.tsx:126`）但未在 effect 体内使用，属无害冗余，不影响本项验收。

### C — 竞态序号守卫

```283:361:frontend/src/stores/useWorkspaceStore.ts
  loadWorkspace: async (taskId: string) => {
    const prevTaskId = get().streamTaskId
    const isTaskSwitch = prevTaskId !== taskId
    const seq = get().workspaceLoadSeq + 1
    // ... set workspaceLoadSeq: seq ...
    try {
      // ... parallel fetches ...
      if (get().workspaceLoadSeq !== seq || get().streamTaskId !== taskId) return
      set({ /* apply */ loading: false, workspaceLoadError: null })
    } catch {
      if (get().workspaceLoadSeq !== seq || get().streamTaskId !== taskId) return
      set({ loading: false, workspaceLoadError: '工作区加载失败，请检查后端是否已启动' })
    }
  },
```

切换任务时（`isTaskSwitch`）才硬清空流式/工件状态（`:294-311`），同任务重载保留已有 `messages`，避免 SSE 期间误清空。

### D — 无任务空态

```386:392:frontend/src/components/TaskStream.tsx
  if (!taskId) {
    return (
      <section className={styles.stream}>
        <div className={styles.streamEmpty}>选择左侧任务或点击「新建任务」开始</div>
      </section>
    )
  }
```

有 `taskId` 且加载失败时展示 `workspaceLoadError` + 重试按钮（`:401-408`），与空态引导区分明确。

### E — 侧栏错误与空列表

```123:131:frontend/src/components/Sidebar.tsx
          {tasksLoading ? (
            <div className={styles.emptyList}>加载任务列表…</div>
          ) : tasksError ? (
            <button type="button" className={styles.errorList} onClick={onRetryTasks}>
              {tasksError}，点击重试
            </button>
          ) : tasks.length === 0 ? (
            <div className={styles.emptyList}>暂无任务</div>
          ) : null}
```

### F — 自动化测试

```
> vitest run --run
 Test Files  11 passed (11)
      Tests  41 passed (41)
   Duration  4.40s
```

## 代码质量抽检

| 检查项 | 结果 |
|--------|------|
| 修改文件均存在 | PASS |
| 明显语法/导入错误 | 未发现 |
| TODO/FIXME/HACK（`useWorkspaceStore.ts`） | 无 |
| 硬编码密钥 | 未发现 |

## 超出范围发现（不影响当前任务判定）

| # | 问题 | 所属模块 | 建议处理方式 |
|---|------|---------|--------------|
| 1 | SSE `useEffect` 依赖数组含未使用的 `loadWorkspace` | `WorkspacePage.tsx` | 可选清理 deps，降低误读；非本 bugfix 验收项 |
