# Bug 修复报告：新建任务残留文案 / 澄清后卡住 / SSE 误重连

## 用户原话

> 第一幅图是个bug，你看我的标注。一个新开的任务，为什么会显示这个，给我修复  
> 还有为什么到需求确认，要等很久，还会出现失败重连，到底是什么原因，给我找出来修复。还有测试要用子agent去测，按照我的sdd流程

## 经验回查

- 是否已有相关经验：**是**
- 相关经验：
  - `澄清提交后 Timeline 停滞` — streamMessage / planSteps 竞态
  - `Task Stream + Mock 总线` — SSE 重连行为
- 为什么仍然犯错：上轮 bugfix 修了 Timeline adapter，但未在 **任务切换时清空 store 流式状态**，也未限制 `ingestWorkflowEvent` 用 `event.label` 更新 streamMessage

## 问题分析

### 现象 A：新建任务顶部出现「证据材料已就绪」等旧文案

- **直接原因**：`loadWorkspace` / `handleNewTask` 切换任务时未清空 `streamMessage`、`workflowEvents`；上一任务的 `stage_progress.message` 残留在 Timeline fallback narration
- **根本原因**：workspace store 把「当前任务 SSE 状态」当作全局单例，缺少 `streamTaskId` 隔离

### 现象 B：澄清后长时间只有「需求已确认」、像卡住

- **直接原因**：
  1. `stage_progress.message = 需求已确认` 被当作唯一 Timeline 内容
  2. Research 节点 LLM 规划 + 检索耗时长，期间若无 agent 事件到达，UI 无进行中提示
- **根本原因**：门禁状态文案与 Agent Timeline 内容混用；澄清提交后缺少即时 planner narration

### 现象 C：偶发「连接中断，正在重连」

- **直接原因**：
  1. 切换任务时 `EventSource.close()` 触发 `onerror`，误判为断线并 toast + 重连
  2. 旧任务 SSE 事件在切换窗口期仍写入新任务 store（无 taskId 校验）
- **根本原因**：SSE 客户端未区分「主动关闭」与「真实断线」

## 修复方案

| 文件 | 修改 |
|------|------|
| `frontend/src/stores/useWorkspaceStore.ts` | `streamTaskId`；`loadWorkspace` 全量清空流式状态；`streamMessageFromWorkflowEvent`；跨任务事件丢弃 |
| `frontend/src/utils/streamMessage.ts` | 新增：过滤内部 label / 门禁短文案 / INIT 快照 |
| `frontend/src/components/agent-timeline/agentTimelineAdapter.ts` | 不展示 gate-only streamMessage；研究等待 narration |
| `frontend/src/services/streamService.ts` | 主动关闭前移除 `onerror`，避免误重连 |
| `frontend/src/pages/WorkspacePage.tsx` | 新建任务 `reset()`；切换任务 `lastSeqRef=0` |
| `backend/src/services/confirmation_service.py` | 澄清提交后立即 `emit_agent_narration`（规划进行中） |

## 验证方式

### 自动化（Tester 子 agent）

- `npm run test -- --run`（frontend）
- 新增 `streamMessage.test.ts`、`agentTimelineAdapter` 研究等待用例

### 用户门禁

1. 完成任务 A 至「证据材料已就绪」→ 点「+ 新建任务」→ **新任务中栏应为空**，无旧文案
2. 提交澄清 → 应看到 planner narration「正在为你规划资料收集…」，而非孤零零「需求已确认」灰条
3. 切换任务时不应频繁弹出重连 toast

## experience.md 更新

见项目 `.sdd/experience.md` 新增「新建任务须清空流式 store」条目。
