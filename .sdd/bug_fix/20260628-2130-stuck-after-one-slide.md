# Bug 修复报告：生成 1 页样页后卡住

## 用户原话

> /sdd-bugfix 生成了1页就卡主了

截图：右侧预览 1/1，侧边栏显示「等待确认大纲」，实际已过大纲确认并生成主题样页。

## 经验回查

- 相关：`20260628-2020-remove-theme-gate-inline-outline-confirm.md`（移除主题门控）
- 为什么仍卡住：该任务在门控移除前已进入 `THEME_DRAFTED + awaiting_theme_confirm=True`；样页生成后 workflow 在门控处停止，批量 slide 从未启动

## 问题分析

- **现象**：仅第 1 页（主题样页）生成，后续 7 页不继续
- **DB 状态**：`current_stage=THEME_DRAFTED`，`awaiting_theme_confirm=True`，`theme_version=0`，`page_count=8`
- **根因**：旧主题确认门控 + `advance_workflow` 在 `should_stop_at_gate` 处 return；无 recovery 覆盖此状态

## 修复方案

| 文件 | 修改 |
|------|------|
| `graph/nodes.py` | 主题完成后 `schedule_advance(task_id)` 确保进入批量生成 |
| `graph/runner.py` | `run_executor_slides_graph` LangGraph 失败时 fallback 到 `executor_slides_node` |
| `recovery.py` | ① `THEME_DRAFTED + awaiting_theme_confirm` 自动 `confirm_theme`；② slides 数 < page_count 时重新调度 |

## 验证

- 刷新页面后不再出现「继续生成」卡片
- 大纲确认后 slide 自动续跑；若中断，打开任务时静默恢复
- 不再出现 `HTML_RENDERING → SLIDE_PLANNING` 转换错误

## experience.md

见「产品口径：仅澄清+大纲需用户确认」条目。
