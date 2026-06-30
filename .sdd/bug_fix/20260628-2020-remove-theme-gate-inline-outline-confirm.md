# Bug 修复报告：移除主题确认门控 + 大纲确认按钮内嵌

## 用户原话

> /sdd-bugfix 修复这个批注的问题，还有大纲确认不需要再出现一个卡片，只需要在大纲卡片的下方，放一个按钮就可以了

批注：生成 PPT 后不需要用户再确认主题，用户只在大纲处确认一次即可。

## 经验回查

- 相关经验：`20260628-1246-retry-failed-theme-loop.md`（主题门禁导致流程卡住）
- 为什么仍然犯错：产品口径未同步到 executor_theme_node，仍设置 `awaiting_theme_confirm` 并 emit `confirmation.required(theme_confirm)`

## 问题分析

- **现象 1**：大纲确认后出现「确认设计」卡片，需二次点击才能生成页面
- **现象 2**：大纲确认按钮在独立 ConfirmationCard 中，与大纲编辑器分离
- **根因**：主题阶段仍作为用户门控；前端 outline 确认 UI 与大纲卡片拆分渲染

## 修复方案

| 层级 | 修改 |
|------|------|
| 后端 `executor_theme_node` | 主题+样页生成后自动确认主题，直达 `SLIDE_PLANNING` |
| 后端 `workflow_service` | 移除 theme `confirmation.required` 事件；不再设置 `awaiting_theme_confirm` |
| 后端 `retry.py` | 主题相关重试改为 `OUTLINE_CONFIRMED`（重生成）或 `SLIDE_PLANNING`（继续） |
| 前端 `TaskStream` | 在大纲卡片底部内嵌「确认大纲，继续生成」按钮 |
| 前端 `ConfirmationCard` | 移除 outline/theme 独立卡片 |
| 前端 `stageMapping` | 步骤 4 文案改为「生成设计」 |

## 验证

- pytest: `tests/test_retry.py`, `tests/test_workflow_service.py`
- 手动：确认大纲 → 自动进入主题生成与逐页生成，不再出现「确认设计」卡片

## experience.md

见「Bugfix: 移除主题确认门控，大纲确认内嵌按钮」条目。
