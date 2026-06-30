# Bug 修复报告：失败重试点击「操作失败」+ 反复主题未确认失败

## 用户原话

> 失败之后的重试卡片，点击重试提示操作失败，而且为什么老是失败，找出原因修复

## 经验回查

- 是否已有相关经验：**是**
- 相关经验：
  - `SSE 门禁 snapshot 未刷新` — 主题确认卡未实时出现，用户未点「确认主题」
  - `澄清提交后 Timeline 停滞` — axios 422 未解析为可读错误
- 为什么仍然犯错：
  1. `retry_failed_stage` 仅用 `task.current_stage` 判断，与 `build_task_snapshot` 使用 `current_stage or status` 不一致
  2. 重试一律 `INIT` 全量重跑，主题类失败会再次撞同一守卫
  3. `confirm_theme` 第二段 `SLIDE_PLANNING` 转换未校验结果仍 `start_slide_generation`
  4. `SlideDeckNode.can_run` 未校验 `theme_version` / `theme_confirmed`
  5. 前端 `retryTask` 在 axios 422 时抛异常 → ConfirmationCard 只显示「操作失败」

## 问题分析

- **现象**：生成失败卡点击重试 → toast「操作失败」；多次重试仍报「没有确认的主题」
- **根因链**：
  1. 主题门禁 UI 未及时出现（上轮已修 snapshot 刷新）→ 用户未确认主题
  2. 编排器/幻灯片管线在无主题确认时尝试进入 `SLIDE_PLANNING` → `THEME_NOT_CONFIRMED` → `FAILED_RETRYABLE`
  3. 重试 API 返回 422 或 transition 失败时，前端 axios 未解析 body
  4. 旧重试逻辑回 `INIT` 重跑整条链路，无法回到 `THEME_DRAFTED` 门禁

## 修复方案

| 文件 | 说明 |
|------|------|
| `backend/src/workflow/retry.py` | 新增：按 `last_error` / checkpoint 解析恢复阶段（主题失败 → `THEME_DRAFTED`） |
| `backend/src/workflow/orchestrator.py` | `retry_failed_stage` 返回 `(ok, message)`；智能恢复 + `ensure_task_stage_migrated` |
| `backend/src/workflow/transitions.py` | 允许 `FAILED_RETRYABLE` 用户重试恢复到门禁/幻灯片阶段 |
| `backend/src/workflow/snapshot.py` | `theme_ready_from_snapshot` |
| `backend/src/workflow/nodes/slides.py` | `SlideDeckNode` 须主题已确认才可运行 |
| `backend/src/services/confirmation_service.py` | `confirm_theme` 校验 `SLIDE_PLANNING` 转换结果 |
| `backend/src/api/routers/tasks.py` | 422 返回具体 `err_msg` |
| `frontend/src/services/workflowService.ts` | `retryTask` 解析 axios 错误体 |
| 测试 | `test_workflow.py` / `test_retry.py` / `test_slide_retry_gate.py` |

## 验证方式

### 前端

1. 触发「没有确认的主题」类失败后点击「重试」
2. 应显示后端具体原因（若仍不可重试），或恢复到主题确认卡（`THEME_DRAFTED`）
3. 点击「确认主题，开始生成页面」后再进入逐页生成

### 终端

```powershell
cd Projects_Repo\1\backend
$env:PYTHONPATH = ".;.."
.\.venv\Scripts\python.exe -m pytest tests/test_workflow.py tests/test_retry.py tests/test_slide_retry_gate.py -q
```

## experience.md 更新

见 `.sdd/experience.md` 新增「失败重试与主题门禁循环」。
