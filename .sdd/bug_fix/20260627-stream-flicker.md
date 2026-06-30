# Bug 修复报告：中栏内容频闪无法使用

## 用户原话

> 现在不只是滚动条抖动，页面中间的内容也在频闪，根本就没法用，找出原因修复

## 经验回查

- 是否已有相关经验：**是**
- 相关经验：
  - `Bugfix: 中栏滚动条抖动无法上滑`
  - `workflow SSE 收到 plan/stage 类事件须增量刷新 planSteps/evidence`
- 为什么仍然犯错：
  1. 上次只修了滚底触发条件，未收敛 **artifact 全量刷新频率**
  2. `ingestWorkflowEvent` 与 `WorkspacePage` **重复**调用 `refreshWorkflowArtifacts`
  3. `agent.plan.step` / `stage.progress` 在检索刷屏时仍每次打 3 个 API，导致 plan/evidence/outline 状态反复 `set` 全树重渲染

## 问题分析

- **现象**：中栏时间线在检索/大纲阶段持续频闪，滚动条抖动加剧，页面不可用
- **影响范围**：TaskStream + AgentTimeline 全流程流式阶段
- **直接原因**：SSE 高频事件 → `refreshWorkflowArtifacts` 风暴 → Zustand 每次写入新对象引用 → React 整树重绘
- **根本原因**：时间线数据已在 `workflowEvents` 增量维护，却仍对 `stage.progress` / `agent.plan.step` 做同步 REST 全量刷新；`task.snapshot` 重复触发大纲拉取；`WorkspacePage` 与 store 双通道重复刷新

## 修复方案

- `frontend/src/utils/workflowArtifactRefresh.ts` — 防抖调度 + artifact 浅比较
- `frontend/src/stores/useWorkspaceStore.ts` — 仅里程碑事件立即刷新；移除 progress/plan.step 刷新；snapshot 无大纲时才拉取；相同数据跳过 set
- `frontend/src/pages/WorkspacePage.tsx` — 删除 SSE 回调内重复 `refreshWorkflowArtifacts`
- `frontend/src/components/agent-timeline/AgentTimeline.tsx` — read-group 稳定 key
- `frontend/src/components/TaskStream.tsx` — 大纲空态单次拉取 guard

## 验证方式

- 前端：`npm run test -- --run` → 50/50 passed
- 手动：新建任务进入检索/大纲阶段，中栏应平滑追加 read/状态行，无整页频闪

## experience.md 更新

- 新增 `Bugfix: 中栏内容频闪（artifact 刷新风暴）`
