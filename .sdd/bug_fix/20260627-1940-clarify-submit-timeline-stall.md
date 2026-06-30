# Bug 修复报告：澄清提交后卡片消失 / 流程不往下走

## 用户原话

> 提交了澄清卡片之后，卡片就消失了，不应该消失的呀。而且，也没有下一步了，偶尔有一个提示是失败重连，交互也不对呀，是页面中间顶部一个弹出 toast 提示，展示3秒后自动消失。给我排查为什么失败了，不往下走，是因为需要进入M2吗

## 经验回查

- 是否已有相关经验：**是**
- 相关经验：
  - `Bugfix: 工作台中栏勿重复展示阶段标题` — 阶段文案不应以低质量形式重复展示
  - `T-002 / T-003: Task Stream + Mock 总线` — SSE 重连与 `handleStreamEvent` 行为
- 为什么仍然犯错：
  1. M1 Agent Timeline 迁移时，`stage.started` 被 legacy adapter 映射为用户可见 narration，与 orchestrator 内部标签 `开始 {STAGE}` 泄漏到 UI
  2. 澄清卡仍绑定 `confirmationKind === 'clarification'` 门禁，提交后 `awaiting_clarification=false` 即卸载，违反 PRD §3.2.2「不删除历史」
  3. `hasAgentEvents` 为 true 时完全禁用 legacy fallback，导致仅有 `agent.narration` 而无 `agent.plan` 时不显示 Planner 计划卡
  4. SSE 收到 `agent.plan` / `stage.completed` 后未刷新 `planSteps`，`loadWorkspace` 在 orchestrator 异步推进前返回空计划
  5. 重连提示仍用 `reconnectBanner` 细条，未按产品要求改为 3s toast

## 问题分析

- **现象**：澄清提交后澄清卡消失；中栏只显示「开始 INTENT_PARSED」等内部标签；无 Planner 计划卡；偶发「连接中断，正在重连」横幅
- **影响范围**：澄清完成后的 Scenario B（规划→检索）全链路 UI
- **直接原因**：
  - 澄清 UI 与活跃门禁耦合，无历史只读态
  - Timeline adapter 过滤/回退逻辑缺陷
  - 工作区 store 未在 workflow 事件后增量刷新 planSteps
- **根本原因**：M1 前端迁移未完成 PRD 要求的「历史保留 + agent.* 事件驱动 Timeline」，仍依赖有缺陷的 legacy 路径与一次性 `loadWorkspace` 快照
- **是否需 M2/LangGraph**：**否**。后端 `submit_clarification` → `schedule_advance` → `ResearchNode` → `run_research_pipeline` 在 M1 已可运行；用户截图中 stage 已到 `EVIDENCE_READY` 说明后端已推进，问题主要在 UI 展示与数据刷新

## 修复方案

### 修改文件

| 文件 | 说明 |
|------|------|
| `frontend/src/components/ClarificationHistory.tsx` | 新增：澄清提交后只读历史卡 |
| `frontend/src/utils/stageMapping.ts` | `shouldShowClarificationHistory()` |
| `frontend/src/components/TaskStream.tsx` | 挂载历史卡；移除 reconnect banner |
| `frontend/src/components/agent-timeline/agentTimelineAdapter.ts` | 过滤内部 stage 标签；planSteps 回退不受 hasAgentEvents 阻断 |
| `frontend/src/stores/useWorkspaceStore.ts` | hydrate 全量替换 workflowEvents；`refreshWorkflowArtifacts`；提交后不清空 trace |
| `frontend/src/pages/WorkspacePage.tsx` | 重连改为 `message.warning` 3s |
| `frontend/src/components/ConfirmationCard.module.css` | 历史卡样式 |
| 测试文件 | adapter / stageMapping 用例 |

### 修改说明

1. 澄清卡提交后通过 `ClarificationHistory` 从 `/clarification` 拉取表单 + brief，以 disabled 态保留在中栏
2. 过滤 `开始 {STAGE}` 类 orchestrator 内部标签，不再作为 narration 展示
3. 存在 `agent.*` 事件但无 `agent.plan` 时，仍从 `planSteps` API 回退渲染计划卡
4. 收到 `agent.plan` / `stage.completed` 等事件时自动刷新 planSteps / evidence / outline
5. SSE 重连提示改为 Ant Design 顶部 toast，3 秒自动消失

## 验证方式

### 前端验证

1. 新建任务，输入 PPT 主题，等待澄清卡出现
2. 填写并「提交回答」→ 澄清卡应变为「已确认需求」只读历史，不消失
3. 数秒内中栏应出现 Planner「深入思考」计划卡（或 narration + 计划步骤）
4. 不应再出现「开始 EVIDENCE_READY」类内部标签
5. 若 SSE 短暂断开，应出现 3s toast「连接中断，正在重连…」，非顶部细条 banner

### 终端验证

```bash
cd Projects_Repo/1/frontend
npm run test -- --run
```

## experience.md 更新

见 `.sdd/experience.md` 新增条目「澄清提交后 Timeline 停滞」。
