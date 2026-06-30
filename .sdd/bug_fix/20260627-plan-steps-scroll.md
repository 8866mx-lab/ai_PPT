# Bug 修复报告：计划卡提前全部完成 + 滚动条抖动

## 用户原话

> 其实后面的步骤都没到呢，这里竟然显示都完成了，这是不对的，而且，这个滚动条还在抖动，跟卡了一样

## 经验回查

- 是否已有相关经验：**是**
- 相关经验：
  - `Bugfix: 中栏滚动条抖动无法上滑` — 已修 `scrollIntoView` / `outlinePages` 触发滚底
- 为什么仍然犯错：
  1. 上次滚动修复未移除 `workflowEvents.length` 依赖，检索阶段大量 `agent.read` 事件仍触发自动滚底
  2. 80px 贴底阈值内用户上滑仍被判为贴底，与程序化滚底形成拉扯
  3. 计划步骤问题为**新根因**：`research.py` 在证据就绪时批量把 6 个宏观步骤全部标为 `completed`，与上次滚动修复无关

## 问题分析

- **现象**：
  1. 「深入思考 · 总计：6 项任务」卡片显示「全部任务已完成」，但实际仍在检索/证据阶段
  2. 中栏滚动条抖动，无法稳定上滑查看上文
- **影响范围**：任务工作区中栏 Agent 时间线与 TaskStream 滚动
- **直接原因**：
  1. `run_research_pipeline` 在检索结束后 `for` 循环将全部 plan step 标为 `completed`
  2. `TaskStream` 的 `useEffect` 依赖 `workflowEvents.length`，每条 read 事件都触发滚底
- **根本原因**：
  1. 宏观计划（6 步全链路）与 Research 节点执行范围未对齐，Research 不应完结步骤 3–6
  2. 自动滚底策略把「时间线增量渲染」等同于「用户需跟随的新消息」

## 修复方案

- **修改文件**：
  - `backend/src/services/pipeline/research.py` — 仅步骤 1（检索）、2（归纳）按阶段推进 running/completed
  - `backend/src/workflow/nodes/pipeline_nodes.py` — Outline 节点推进步骤 3
  - `frontend/src/utils/planStepProgress.ts` — 按 `currentStage` 钳制计划步骤显示上限（防御陈旧 SSE）
  - `frontend/src/components/agent-timeline/agentTimelineAdapter.ts` — 渲染前 normalize plan
  - `frontend/src/components/TaskStream.tsx` — 移除 `workflowEvents.length` 滚底依赖；wheel 上滑解除贴底；程序化滚动 guard
  - `frontend/src/utils/streamScroll.ts` — `scrollStreamToBottom` 辅助
  - `frontend/src/test/agentTimelineAdapter.test.ts` — 新增钳制用例

## 验证方式

- **前端验证**：
  1. 新建任务，进入检索阶段：计划卡应仅显示步骤 1–2 完成，步骤 3–6 为 pending
  2. 检索进行中上滑中栏：滚动条应稳定，不再抖动
  3. 大纲生成后：步骤 3 显示 completed
- **终端验证**：
  ```bash
  cd Projects_Repo/1/frontend && npm run test -- --run
  ```
  结果：46/46 passed

## experience.md 更新

- 新增 `Bugfix: 宏观计划步骤提前全部完成`
- 更新 `Bugfix: 中栏滚动条抖动` 补充 workflowEvents 与 wheel 规则
