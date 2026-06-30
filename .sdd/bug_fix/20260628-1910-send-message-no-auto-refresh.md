# Bug 修复报告：发送消息后需手动刷新才能看到下一步

## 用户原话

> 提交输入后，还是不能自己出现下一步任务流程，还是需要我刷新页面

用户在修复首条消息 workflow 静默卡住问题后，发现虽然后端推进了，但前端 UI 不自动刷新。

## 经验回查

- 是否已有相关经验：**部分有**（前端 SSE 订阅机制，workflowArtifactsRefresh 调度器）
- 相关经验：experience.md 有「Timeline 校验顺序」、「workflow 卡住」，但无「前端 loadWorkspace race condition」专项
- 为什么仍然犯错：`TaskStream.handleSend` 发送消息后立即 `loadWorkspace`，没考虑后端 workflow 异步推进的时序；`applySnapshot` 无 revision 检查允许旧快照覆盖新的

## 问题分析

- **现象**：发送消息后 UI 仍显示旧状态（如 INIT），必须手动刷新页面才能看到澄清表单/Timeline
- **影响范围**：所有通过聊天输入触发 workflow 的场景
- **直接原因**：`handleSend` → `loadWorkspace` 立即调用 → 获取到旧 snapshot（INIT）→ 覆盖 SSE 推送的新 snapshot
- **根本原因**：
  1. **时序竞争**：`POST /messages` 后端异步执行 `schedule_advance`，前端立即 GET `/snapshot` 拿到旧数据
  2. **无 revision 守卫**：`applySnapshot` 无 revision 比较，旧 snapshot 可覆盖新的
  3. **SSE 刷新不全**：`ingestWorkflowEvent` 仅对 `stage.completed` 等事件触发 snapshot 刷新，`stage.started` / `clarify.trace` 不触发

## 修复方案

| 文件 | 修改 |
|------|------|
| `TaskStream.tsx` | `handleSend` 删除 `loadWorkspace` 调用（messages 已单独刷新；让 SSE 驱动 stage 更新） |
| `useWorkspaceStore.ts` | `applySnapshot` 添加 revision 守卫，旧 snapshot 不覆盖新的 |
| `useWorkspaceStore.ts` | `ingestWorkflowEvent` 扩展刷新触发，包括 `stage.started` / `clarify.trace` |

## 验证方式

- **子 agent 测试**：curl API flow 确认后端 SSE 正常发送 4 个 workflow 事件（包括 `stage.started` / `clarify.trace`）
- **前端验证**：
  1. 新建任务
  2. 发送首条消息
  3. **无需刷新**，应自动显示澄清表单或 Timeline 旁白
  4. 检查 DevTools Network → EventStream，确认收到 `workflow` 事件

## experience.md 更新

见「Bugfix: 发送消息后 UI 不自动刷新」条目。
