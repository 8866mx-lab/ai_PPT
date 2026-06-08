# T-007 完成报告：任务 CRUD + 会话搜索功能闭环

完成时间：2026-06-07

---

## 修改 / 新增的文件

### 后端
- `backend/src/api/routers/tasks.py` — GET/POST/GET{id}/DELETE `/api/tasks`
- `backend/src/services/task_service.py` — 列表 keyword 过滤、分页、CRUD、级联删除
- `backend/src/models/task.py` — Pydantic 响应/请求 schema
- `backend/src/utils/status_mapping.py` — status → ui_step 映射、时间格式化
- `backend/src/main.py` — 注册 tasks 路由
- `backend/tests/test_tasks.py` — 6 项 API 测试（含级联删除 messages）

### 前端
- `frontend/.env` — `VITE_USE_MOCK=false`（侧栏走真实 API）
- `frontend/src/services/taskService.ts` — 已有真实 API 分支，无需改动
- `frontend/vite.config.ts` — 已有 `/api` → `8099` 代理，无需改动

### 配置
- `pyproject.toml` — ruff 忽略 `B008`（FastAPI Depends 惯例）

---

## 验收对照

| 验收项 | 状态 |
|--------|------|
| GET /api/tasks keyword + 分页 | ✅ |
| POST /api/tasks 写入 SQLite | ✅ |
| GET /api/tasks/{id} 详情 | ✅ |
| DELETE 级联 messages 等 | ✅ |
| VITE_USE_MOCK=false 侧栏真实 API | ✅ |
| vite proxy /api → 8099 | ✅ |
| 真实联调（8099 POST/GET/DELETE） | ✅ |

---

## 质量门禁

- `$PY -m ruff check backend/src backend/tests` ✅
- `$PY -m mypy backend/src backend/tests` ✅
- `$PY -m pytest backend/tests` ✅（8 passed）
- `npm run type-check` ✅
- `npm run lint` ✅
- `npm run build` ✅

---

## 联调说明

```powershell
# 初始化数据库
cd backend
$env:PYTHONPATH = ".."
$PY -m scripts.init_db

# 启动后端（8099）
$PY -m uvicorn src.main:app --host 127.0.0.1 --port 8099

# 启动前端（5199，代理 /api → 8099）
cd ../frontend
npm run dev
```

侧栏「新建任务」→ POST `/api/tasks`；搜索框 → GET `/api/tasks?keyword=...`；删除 → DELETE `/api/tasks/{id}`。

---

## 说明

- `ui_step` 由 `status` 按 api-contracts.md 映射计算，未单独存库
- `slide_count` 由 slides 表 count 子查询得出
- GET 404 使用 JSONResponse 返回 `{code:404, message:"任务不存在", data:null}`
- API Key 未涉及；敏感配置仍在 `backend/.env`

**本功能已完成，等待 Orchestrator 调度 Tester 验证。**
