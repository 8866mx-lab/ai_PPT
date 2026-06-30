# Bug 修复报告：首条消息后流程不推进

## 用户原话

> 这个问题我说过多少遍了，总是不自动出现下一步任务，你能不能新开一个子agent，自己做测试，现在任务流程很不流畅

截图：新建任务发送「我想做一个PPT，是关于欧洲战争历史的」后，仅显示用户气泡，无澄清/Timeline/下一步。

## 经验回查

- 是否已有相关经验：**部分有**（Timeline 展示、LangGraph 职责边界），但无「首条消息 workflow 静默失败」专项
- 相关经验：Phase 2 `workflow_service` 接管主路径；`schedule_advance` → `advance_workflow`
- 为什么仍然犯错：Phase 2 引入外层 `acquire_lease` 与 `advance_once` 内层 lease 嵌套，SQLite 存 naive datetime 与 Python aware UTC 比较触发 `TypeError`，异常在 `_workflow_wrapper` 被吞掉，前端无 SSE 事件

## 问题分析

- **现象**：首条消息后 task 停在 `INIT`，`workflow_events` 为 0，UI 只有用户消息
- **影响范围**：所有经 `workflow_service.advance_workflow` 的早期门控（ParseBrief / Clarify）
- **直接原因**：`workflow_service.py:355` 与 `orchestrator.py:274` 双重 `acquire_lease`
- **根本原因**：`lease.py:37` 比较 `lease_expires_at < now` 时 naive/aware 混用；异常被 `workflow_service.py:416` 仅记日志不抛出

## 修复方案

| 文件 | 修改 |
|------|------|
| `workflow_service.py` | 早期门控直接调 `advance_once`，不再在外层 acquire lease；图段仍单独 acquire/release |
| `lease.py` | 统一 naive UTC；`synchronize_session=False` 避免 ORM 同步比较 |
| `recovery.py` | `_utcnow()` 改为 naive UTC，与 lease 一致 |

## 验证方式

- **pytest**：
  ```powershell
  cd backend
  $env:PYTHONPATH=".."
  .\.venv\Scripts\python.exe -m pytest tests/test_orchestrator.py::test_sequential_lease_acquire_does_not_crash tests/test_workflow_service.py::test_advance_workflow_first_message_advances_from_init -q
  ```
- **前端**：新建任务 → 发送首条消息 → 应出现 ParseBrief 后澄清或 Timeline 旁白

## experience.md 更新

见「Bugfix: 首条消息后 workflow 静默卡住」条目。
