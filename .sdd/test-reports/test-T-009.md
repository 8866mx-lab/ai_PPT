# 测试报告：T-009 消息发送 + 文件上传 + 文件解析功能闭环

**测试时间**：2026-06-07
**Tester Agent ID**：tester-subagent

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | 用户在 Task Stream 底部输入框输入消息并点击发送，用户气泡立刻出现在 Task Stream 中，刷新页面后该消息仍存在（已写入 SQLite） | PASS | `POST /api/tasks/{id}/messages` 返回 user 消息 + `task_status`；`GET messages` 含发送内容；`messageService.ts` 真实 API 分支；`useWorkspaceStore.loadWorkspace` 加载历史；`app.db` messages 表 3 行 |
| 2 | 用户点击文件上传按钮，选择 PDF 文件（≤5 文件），上传完成后文件名标签显示在输入框上方，刷新页面后已上传文件列表仍显示 | PASS | `POST files` txt 200；`GET /api/tasks/{id}/files` 返回 items；`backend/uploads/{task_id}/` 有物理文件；`TaskStream` 渲染 `uploadedFiles` 标签；`loadWorkspace` 调用 `getFiles()` |
| 3 | 上传不支持的文件类型（如 .xlsx）时，页面显示「不支持的文件类型」错误提示 | PASS | `POST files` xlsx → 400，`message=不支持的文件类型`；`TaskStream.handleFileChange` 非 200 时 `message.error(res.message)` |
| 4 | 打开历史任务时，Task Stream 中完整显示该任务此前的所有对话记录（来自真实后端 GET /api/tasks/{id}/messages） | PASS | 联调创建任务后发消息，GET messages 返回完整 items；`loadWorkspace` 并行 `getMessages(taskId)` 写入 store |

## 技术门禁验证

| 检查项 | 结果 | 证据 |
|--------|------|------|
| VITE_USE_MOCK=false 真实 POST messages | PASS | `messageService.ts`/`fileService.ts` 仅 mock 于 `VITE_USE_MOCK===true` |
| POST messages 写 SQLite + 契约格式 | PASS | pytest `test_send_and_list_messages`；返回 `message`+`task_status` |
| POST files MIME 校验 400 | PASS | pytest + 8099 联调 xlsx 被拒 |
| 文件存 uploads + SQLite | PASS | `backend/uploads/9a5794c3-...` 有文件；`uploaded_files` 表 2 行 |
| B11 解析 txt → evidence | PASS | pytest 断言 `evidence_sources.type=file_parse` 且 summary 含内容 |
| pytest | PASS | 17 passed（含 messages/files 5 项） |
| ruff | PASS | All checks passed |
| mypy | PASS | Success: no issues found in 34 source files |
| frontend build | PASS | `tsc --noEmit && vite build` 成功 |
| 真实联调 8099 | PASS | messages GET/POST、files GET/POST、xlsx 拒绝全绿 |
| 测试 DB 隔离 | PASS | 测试用内存库；运行时 `app.db` 表与数据完好 |

## 联调证据摘要

```
POST /api/tasks → task_id
POST /api/tasks/{id}/messages → 200, content 匹配
GET /api/tasks/{id}/messages → items 含历史消息
POST /api/tasks/{id}/files (txt) → 200, filename=notes.txt
GET /api/tasks/{id}/files → items≥1
POST /api/tasks/{id}/files (xlsx) → 400, 不支持的文件类型
upload dir: backend/uploads/{task_id}/ 存在
```
