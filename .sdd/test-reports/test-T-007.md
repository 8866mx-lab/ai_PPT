# 测试报告：T-007 任务 CRUD + 会话搜索功能闭环

**测试时间**：2026-06-07
**Tester Agent ID**：tester-subagent

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | 用户点击侧栏「+ New Chat」按钮，侧栏立刻出现新建任务卡片，刷新页面后卡片仍然存在（数据已写入 SQLite） | PASS | `POST /api/tasks` 返回 200 且含完整任务对象；模拟刷新（新 GET）仍可见；`backend/data/app.db` tasks 表有对应行；前端 `handleNewTask` → `addTask` → `createTask` 走真实 API（`VITE_USE_MOCK=false`） |
| 2 | 用户在侧栏搜索框输入关键字，任务列表实时过滤，只显示标题包含该关键字的任务 | PASS | `GET /api/tasks?keyword=Tester-T007` 返回 1 条匹配；`keyword=NONEXISTENT_KEYWORD_XYZ` 不含该任务；前端 `handleSearchChange` 调用 `fetchTasks(keyword)` |
| 3 | 用户点击删除按钮并确认，任务卡片从列表消失，刷新页面后该任务不再出现 | PASS | `DELETE /api/tasks/{id}` 返回 `deleted:true`；刷新 GET 列表无该任务；SQLite 查询无残留 |
| 4 | 用户点击历史任务卡片，工作区切换到该任务，顶栏显示该任务标题 | PASS | `GET /api/tasks/{id}` 返回正确 title；`Sidebar.handleSelectTask` 导航至 `/workspace/{id}`；`WorkspacePage` 以 `activeTask.title` 驱动 `TopBar` |

## 技术门禁验证

| 检查项 | 结果 | 证据 |
|--------|------|------|
| VITE_USE_MOCK=false 不走 Mock | PASS | `frontend/.env` 为 false；`taskService.ts` 仅 `VITE_USE_MOCK === 'true'` 时调用 mock |
| GET /api/tasks 分页格式 | PASS | 响应含 items/total/page/page_size；item 含 id/title/scene_type/status/ui_step/page_count/slide_count/created_at/updated_at |
| POST 写入 SQLite | PASS | 创建后 sqlite3 查询 tasks 表有记录 |
| DELETE 级联删除 | PASS | pytest `test_delete_task_cascades_messages` 通过；运行时 DELETE 后 DB 无残留 |
| pytest | PASS | 8 passed |
| ruff | PASS | All checks passed |
| mypy | PASS | Success: no issues found in 23 source files |
| frontend build | PASS | vite build 成功（VITE_USE_MOCK=false） |
| 真实联调 | PASS | 8099 健康检查 OK；完整 CRUD 闭环脚本全绿 |
| vite proxy /api → 8099 | PASS | `vite.config.ts` 代理配置正确；`VITE_API_BASE_URL=/api` |
| CORS | PASS | `config.py` 含 5175/5199 origins |
| 测试 DB 隔离 | PASS | `conftest.py` 使用 `:memory:` + dependency_overrides；pytest 后运行时 app.db 表结构完整 |
| 密钥泄露 | PASS | 后端源码与完成报告无真实 Key |

## 联调证据摘要

```
health: {"code":200,"message":"success","data":{"status":"ok","version":"0.1.0"}...}
POST /api/tasks → 200, task_id 已生成
GET /api/tasks → total≥1, 含新建任务
GET ?keyword=Tester-T007 → 1 条匹配
GET /api/tasks/{id} → title 正确
DELETE /api/tasks/{id} → deleted:true
GET 刷新 + SQLite → 任务已不存在
ALL CRUD CHECKS PASSED
```
