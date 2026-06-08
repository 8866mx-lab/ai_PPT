# T-008 / T-009 完成报告：系统设置 + 消息/文件闭环

完成时间：2026-06-07

---

## 修改 / 新增的文件

### 后端 — T-008 系统设置
- `backend/src/api/routers/settings.py` — GET/PUT/POST `/api/settings`、`/api/settings/test`
- `backend/src/services/settings_service.py` — SQLite 读写、Key 脱敏、`sync_runtime_settings`、httpx 连通性测试（`trust_env=False`）
- `backend/src/models/settings.py` — Pydantic schema
- `backend/src/main.py` — 注册 settings 路由；启动时从 DB 同步内存配置
- `backend/tests/test_settings.py` — 4 项测试（脱敏、持久化、缺 Key、trust_env）

### 后端 — T-009 消息与文件
- `backend/src/api/routers/tasks.py` — GET/POST messages、GET/POST files
- `backend/src/services/message_service.py` — 列表、发送（生成中 409）
- `backend/src/services/file_service.py` — 上传校验、存储、列表
- `backend/src/services/file_parser.py` — B11 解析（pypdf / python-docx / txt / 图片元数据）
- `backend/src/models/message.py`、`backend/src/models/file.py` — Pydantic schema
- `backend/src/db/models.py` — `UploadedFile.created_at`
- `backend/src/db/migrate.py` — SQLite 增量迁移 `uploaded_files.created_at`
- `backend/src/db/session.py`、`backend/scripts/init_db.py` — 调用迁移
- `backend/tests/test_messages_files.py` — 5 项测试

### 前端
- `frontend/.env` — `VITE_USE_MOCK=false`（已配置）
- `frontend/src/services/settingsService.ts` — 已有真实 API 分支
- `frontend/src/services/messageService.ts` — 已有真实 API 分支
- `frontend/src/services/fileService.ts` — 新增 `getFiles()` 真实 API
- `frontend/src/stores/useWorkspaceStore.ts` — `loadWorkspace` 加载已上传文件
- `frontend/src/components/TaskStream.tsx` — 文件标签来自 store；上传后刷新 workspace
- `frontend/src/mocks/files.ts`、`frontend/src/mocks/index.ts` — 新增 `mockGetFiles`

### 契约
- `docs/api-contracts.md` — 补充 `GET /api/tasks/{task_id}/files`

### 依赖
- `pyproject.toml` — `python-multipart`、`pypdf`、`python-docx`

---

## 验收对照

### T-008

| 验收项 | 状态 |
|--------|------|
| GET /api/settings Key 脱敏（`*_key_set` boolean） | ✅ |
| PUT /api/settings 写入 SQLite + 同步内存配置 | ✅ |
| POST /api/settings/test httpx trust_env=False | ✅ |
| Key 缺失时返回明确错误 | ✅ |
| VITE_USE_MOCK=false SettingsDrawer 真实 API | ✅ |
| 8099 真实联调 | ✅ |

### T-009

| 验收项 | 状态 |
|--------|------|
| POST messages 写入 SQLite，GET 可恢复历史 | ✅ |
| POST files MIME 校验（不合规 400） | ✅ |
| 文件存 `uploads/{task_id}/`，SQLite 有记录 | ✅ |
| B11 解析 txt → evidence_sources（file_parse） | ✅ |
| 刷新后文件标签仍显示（GET files + store） | ✅ |
| VITE_USE_MOCK=false TaskStream 真实 API | ✅ |
| 8099 真实联调 | ✅ |

---

## 质量门禁

- `$PY -m ruff check backend/src backend/tests` ✅
- `$PY -m mypy backend/src backend/tests` ✅
- `$PY -m pytest backend/tests` ✅（17 passed）
- `npm run type-check` ✅
- `npm run lint` ✅

---

## 联调说明

```powershell
cd backend
$env:PYTHONPATH = ".."
$PY -m scripts.init_db   # 含 uploaded_files.created_at 迁移

$PY -m uvicorn src.main:app --host 127.0.0.1 --port 8099

cd ../frontend
npm run dev   # 代理 /api → 8099
```

- 设置抽屉：GET/PUT/POST `/api/settings`、`/api/settings/test`
- Task Stream：POST/GET `/api/tasks/{id}/messages`；POST/GET `/api/tasks/{id}/files`

---

## 说明

- `main.py` 中 `settings` 模块与 `AppSettings` 变量命名冲突，已改为 `settings_router` / `app_settings`
- 已有业务库缺 `uploaded_files.created_at` 列时，`migrate.py` 自动 ALTER TABLE
- Agent 状态机（发消息后推进 status）留待 T-010；当前 POST messages 保持 `task_status=created`
- 外部服务 Key 未配置时，settings/test 返回 `API Key 未配置`（降级验收，非真实服务联调通过）
- API Key 仅存 SQLite settings 表，完成报告未写入任何真实 Key 值

**本功能已完成，等待 Orchestrator 调度 Tester 验证。**
