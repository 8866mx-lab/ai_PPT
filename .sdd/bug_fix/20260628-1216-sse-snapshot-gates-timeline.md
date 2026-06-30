# Bug 修复报告：澄清/证据/主题门禁需刷新才出现 + 失败卡置顶 + 大纲与计划卡状态回退

## 用户原话

> 第一，此时并没有出现选项，是我刷新页面才出现的，我希望不刷新页面也可以出现。
> 第二，归纳关键证据，这一步还是需要我页面刷新才能看到后面的
> 第三，到了逐页规划内容，又卡主不动了，我刷新页面后，看到提示，生成失败，说是没有确认的主题，但是前面不是都确认过了吗。而且，这个弹窗也不应该在顶部，应该在下面，这个应该按照任务顺序的。而且这个弹窗出来之后，之前生成的大纲也消失了，任务卡片已完成的也显示成未完成的了

## 经验回查

- 是否已有相关经验：**是**
- 相关经验：
  - `Bugfix: 澄清提交后 Timeline 停滞` — workflow SSE 后须刷新 planSteps/evidence
  - `Bugfix: SSE 重连导致澄清/artifact 重复拉取` — snapshot 与门禁 UI 依赖 `task.snapshot` / `/clarification`
  - `Bugfix: 计划步骤进度与 stage 不一致` — `normalizePlanByStage` 按 stage 裁剪
- 为什么仍然犯错：
  1. 上轮只加了 `refreshWorkflowArtifacts`，**未在 SSE 后刷新 authoritative snapshot**；`confirmationKindFromSnapshot` 仍读过期 snapshot，澄清/主题选项不出现
  2. `confirmation.required` 仅对 `outline_confirm` 刷新 artifact，遗漏 `clarification` / `theme_confirm`
  3. `agent.plan` / `agent.plan.step` 未触发 artifact 刷新，证据归纳后 Timeline 停滞
  4. `FAILED_RETRYABLE` 的 `ConfirmationCard` 与门禁卡共用 `showControlCard`，渲染在 Timeline **之前**
  5. `normalizePlanByStage` 对 `FAILED_RETRYABLE` 走 default cap(0)，已完成计划步被降级为 pending
  6. 大纲编辑区仅 `confirmationKind === 'outline'` 时展示，失败后 `confirmationKind=null` 导致大纲「消失」

## 问题分析

- **现象**：澄清选项、证据后续步骤、主题确认卡需 F5；流程看似卡在「逐页规划」；刷新后顶部出现「生成失败 / 没有确认的主题」；大纲与已完成计划步回退
- **影响范围**：澄清 → 检索 → 大纲 → 主题 → 幻灯片全链路实时 UI
- **直接原因**：实时路径只 ingest `workflow` 事件，不更新 snapshot / artifacts；失败态 UI 排序与 plan 归一化逻辑不当
- **根本原因**：SSE 仅在连接时推送一次 `task.snapshot`，后续阶段推进只靠 workflow 事件，前端未在门禁/阶段事件后拉取 GET `/snapshot` + artifact APIs
- **主题未确认后端错误**：用户未看到主题确认卡（snapshot 过期），流程在 `THEME_DRAFTED` 门禁处与后续 slide 推进发生冲突；修复实时主题卡可阻断该类误操作

## 修复方案

| 文件 | 说明 |
|------|------|
| `frontend/src/stores/useWorkspaceStore.ts` | 新增 `refreshSnapshot`；`scheduleWorkflowStateRefresh` 在 `confirmation.required` / `stage.completed` / `stage.failed` / `agent.plan*` 后拉 snapshot+artifacts；`stage.failed` 不再污染 `streamMessage` |
| `frontend/src/utils/stageMapping.ts` | 拆分 `shouldShowGateControlCard` 与 `shouldShowFailureControlCard` |
| `frontend/src/components/TaskStream.tsx` | 门禁卡仍在 Timeline 前；失败/暂停卡移至 Timeline+大纲之后；失败态只读大纲；扩展 auto-scroll 依赖 |
| `frontend/src/utils/planStepProgress.ts` | `FAILED_RETRYABLE` / `FAILED_FINAL` 保留 plan 步真实 status |

## 验证方式

### 前端验证

1. 重启前端后新建任务，发送「我想做一个 PPT」
2. **不刷新**：数秒内应出现澄清选项卡（无需 F5）
3. 提交澄清后，计划卡应推进；「归纳关键证据」完成后应自动出现 read/summary/后续步骤
4. 大纲确认后应出现主题确认卡（不刷新）
5. 若进入 `FAILED_RETRYABLE`：失败卡应在流底部（Timeline 之后），大纲以只读形式保留，已完成计划步不应全部变灰

### 终端验证

```powershell
cd Projects_Repo\1\frontend
npm run test -- --run
```

结果：53/53 passed（2026-06-28）

## experience.md 更新

见 `.sdd/experience.md` 新增「SSE 门禁 snapshot 未刷新」条目。
