# Bug 修复报告：滚动条持续抖动

## 用户原话

> 这个滚动条一直在抖，修复

## 经验回查

- 是否已有相关经验：**是**
- 相关经验：
  - `Bugfix: 中栏滚动条抖动无法上滑` — 移除 `workflowEvents.length` 依赖，只跟 `messages`/`streamMessage`
  - `Bugfix: 中栏内容频闪（artifact 刷新风暴）` — 减少 artifact 全量刷新频率
- 为什么仍然犯错：
  1. 前两次修复了**触发源**，但没修**触发频率**
  2. `streamMessage` 在 `ingestWorkflowEvent` 中无条件写入，即使内容相同也会触发 state 更新
  3. legacy `status` 事件也无条件写入 `streamMessage`
  4. 每次 state 更新都会触发依赖 `streamMessage` 的 useEffect，即滚动逻辑

## 问题分析

- **现象**：中栏滚动条持续抖动，即使内容不变也在不断触发滚动
- **影响范围**：所有流式阶段（检索、大纲、生成）
- **直接原因**：`streamMessage` 频繁被设置为相同值 → useEffect 触发 → `scrollStreamToBottom` 执行 → 抖动
- **根本原因**：Zustand store 的 `set()` 即使内容相同也会触发 re-render，需要在写入前判断内容是否真的变化

## 修复方案

### 修改文件

**`frontend/src/stores/useWorkspaceStore.ts`**

1. `ingestWorkflowEvent`: 只有当 `streamMessage` 真正变化时才写入 state
2. `handleStreamEvent` (legacy status): 对比 `streamMessage` 避免无效更新

### 修复细节

```typescript
// Before (line 240-247)
return {
  workflowEvents,
  lastEventSequence: event.sequence,
  streamMessage,  // 无条件写入
  clarifyTraceStream,
  clarifyTraceElapsedMs,
  clarifyError,
}

// After
const nextState: Partial<typeof state> = {
  workflowEvents,
  lastEventSequence: event.sequence,
  clarifyTraceStream,
  clarifyTraceElapsedMs,
  clarifyError,
}
if (streamMessage !== state.streamMessage) {
  nextState.streamMessage = streamMessage
}
return { ...state, ...nextState }
```

类似修复应用于 legacy status 事件处理。

## 验证方式

- **前端测试**：`npm run test -- --run` → 50/50 passed
- **手动验证**：
  1. 新建任务进入检索阶段
  2. 观察中栏滚动条，应平滑追加内容，无抖动
  3. 大纲、生成阶段同样稳定

## experience.md 更新

- 更新 `Bugfix: 中栏滚动条抖动无法上滑` — 补充 streamMessage 无效更新根因
