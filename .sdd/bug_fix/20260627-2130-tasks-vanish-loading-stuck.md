# Bug 修复报告：历史任务消失 / 中栏一直加载中

## 用户原话

> 历史任务消失了，页面中间什么都没了

## 经验回查

- 相关：`新建任务须清空流式 store` — 上轮 `handleNewTask` 里 `reset()` 过激
- 重复犯错：为修「残留文案」在新建任务前全量 `reset()`，未考虑 URL 未切换时的空窗期

## 问题分析

### 现象
- 侧栏「暂无任务」
- 中栏仅「加载中…」，无内容

### 根因
1. **`handleNewTask` 先 `reset()` 再 `addTask()`**：URL 仍是旧任务时 workspace 已被清空；若 `createTask` 失败（后端未启动），无法恢复，中栏空白
2. **SSE `status`/`slide_ready` 触发完整 `loadWorkspace`**：每次 `loading=true` 并清空 slides/plan；与进行中加载竞态，易卡在加载态
3. **`loadWorkspace` 无序号守卫**：旧请求后返回会覆盖新任务状态
4. **`TaskStream` 使用 `taskId ?? activeTaskId`**：路由在 `/` 时仍用旧 activeTaskId，与 reset 后 workspace 不一致
5. **侧栏 API 失败只显示「暂无任务」**：与真实空列表无法区分

## 修复

| 文件 | 修改 |
|------|------|
| `useWorkspaceStore.ts` | `workspaceLoadSeq` 防竞态；仅任务切换时硬清空；`workspaceLoadError` |
| `WorkspacePage.tsx` | 移除新建前 `reset()`；SSE 改增量 refresh；`taskId` 仅来自路由 |
| `TaskStream.tsx` | 无 taskId 空态；加载失败重试 |
| `Sidebar.tsx` | 区分加载中/失败/空列表 |

## 验证

- `npm run test -- --run`
- Tester 子 agent 独立验证
