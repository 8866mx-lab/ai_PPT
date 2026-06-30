# Bug 修复报告：中栏滚动条抖动 / 无法上滑

## 用户原话

> 这个进度条滚动的交互是有问题的，一直在抖，我也没发往上滑，看不到上面的东西

## 经验回查

- 无直接相关；属 TaskStream 自动滚动与门禁 UI 交互新问题

## 问题分析

- **现象**：大纲确认阶段滚动条抖动，无法向上查看上文
- **根因**：`scrollIntoView({ behavior: 'smooth' })` 在 `outlinePages`/消息等每次更新时强制滚到底；大纲编辑阶段仍 `isWorkflowStreamActive=true`，与用户上滑冲突

## 修复

- `shouldStickStreamToBottom`：大纲/澄清/主题门禁时禁用自动滚动
- `stickToBottomRef`：仅当用户已在底部附近时才跟随新内容
- 用 `scrollTop` 瞬时定位，移除 smooth `scrollIntoView`
- 从自动滚动依赖中移除 `outlinePages`

## 验证

- vitest：`streamScroll` + `agentStageCards` 新增用例
