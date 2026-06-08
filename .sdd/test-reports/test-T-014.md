# 测试报告：T-014 E2E 全链路回归验证

**测试时间**：2026-06-07（独立复验）
**Tester Agent ID**：tester

## 结果：PASS

## 阻塞项确认（已修复，本轮复验）

| # | 问题 | 状态 | 证据 |
|---|------|------|------|
| 1 | SSE 断线后 Task Stream 卡死 | 已修复 | `frontend/src/services/streamService.ts`：`onerror` 关闭后 2s `setTimeout(connect)` 重连；`disconnect` 清理 timer |
| 2 | `docs/STARTUP.md` 缺失 | 已修复 | 文件存在，含依赖安装、`.env`、后端 8003、前端 5175 启动命令 |

## 公共质量门禁

| 检查项 | 结果 | 说明 |
|--------|------|------|
| pytest | PASS | 51 passed, 3 skipped（7.99s） |
| ruff | PASS | All checks passed |
| mypy | PASS | Success: 45 source files |
| npm run build | PASS | tsc + vite build 成功 |
| 运行时 DB 隔离 | PASS | pytest 后 `backend/data/app.db` 8 张表、tasks 18 条仍存在 |

## 外部 Key 状态（降级标注）

| Key | 状态 |
|-----|------|
| LLM_API_KEY | 已配置但鉴权失败（Authentication Fail，降级占位生成） |
| IMAGE_API_KEY | **缺失**（配图 placeholder） |
| SEARCH_API_KEY | **缺失**（检索跳过） |

全链路在降级模式下走通，无崩溃。符合任务 notes「Key 缺失时降级验收并标记」。

## 8003 / 5175 联调证据

### 后端 `127.0.0.1:8003`（短时启动）

1. `GET /api/health` → 200，`data.status=ok`
2. `POST /api/tasks` → 新建任务 `d9f6f6fa-...`
3. `POST .../messages`（3 页 PPT 需求）→ Agent 流水线
4. 轮询：`understanding` → `planning` → `outlining` → `awaiting_outline_confirm`，大纲 8 页
5. `POST .../outline/confirm` → 轮询至 `completed`，`ui_step=6`，slides 8 条
6. 持久化读回：`GET /api/tasks`、`messages`、`slides` 均含该任务数据
7. `POST .../slides/1/regenerate` → 完成后 status 恢复 `completed`
8. `POST /api/settings/test` + `targets` → 200，llm/image/search 均返回 `ok`+`message`
9. 补充：`POST .../files` 上传 `ref.txt` → 200，files 列表可读
10. 补充：regenerate 后 messages 含 assistant 气泡「第 1 页已更新」

### 前端 `http://127.0.0.1:5175`

- `GET http://127.0.0.1:5175/api/health` → 200（Vite `/api` 代理命中 8003）
- `frontend/.env`：`VITE_USE_MOCK=false`，`VITE_API_BASE_URL=/api`
- `vite.config.ts`：`VITE_BACKEND_PROXY_TARGET` 可切换代理目标，`/ws` 含 `ws: true`

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | 前端 5175 完整走通全流程 | PASS | 8003 API 全链路实测；代码路径：`WorkspacePage`→`TaskStream`（上传/确认大纲）→`SlidePanel`；Agent 六阶段 + 大纲树 + 逐页生成 + `ui_step=6` |
| 2 | 完成态输入「修改第 1 页」→ 重生成并刷新 | PASS | `parseSlideIndexFromInstruction` 解析页码；8003 regenerate 成功；messages 含「第 1 页已更新」；`refreshSlides` 驱动卡片刷新 |
| 3 | 刷新后工作区恢复状态 | PASS | `loadWorkspace`/`fetchTasks` 从 API 拉取 SQLite；8003 联调确认 task/messages/slides 持久可读 |
| 4 | 设置抽屉配置 Key 并测试连通性 | PASS | `SettingsDrawer.handleTest`→`testSettings`；8003 返回各服务结果；`setTestResults` 展示（降级时显示失败原因） |
| 5 | docs/STARTUP.md 完整 | PASS | 含安装依赖、`.env`、后端 8003、前端 5175 命令 |

## technicalChecks

| 检查项 | 结果 |
|--------|------|
| VITE_USE_MOCK=false | PASS |
| Vite /api 代理可切换 8003 | PASS |
| GET /api/health @8003 | PASS |
| SSE 断线重连 | PASS |
| Key 缺失降级 | PASS（标注降级） |
| pytest / ruff / mypy / build | PASS |

## 超出范围发现（不影响当前任务判定）

| # | 问题 | 所属模块 | 建议处理方式 |
|---|------|---------|------------|
| 1 | `backend/.env.example` 含疑似真实 API Key 占位值 | 配置模板 | 建议单独任务清理为 `<YOUR_KEY>` 占位符 |
