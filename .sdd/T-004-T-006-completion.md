# T-004 / T-005 / T-006 完成报告：后端基础设施（pycore + SQLite + 健康检查）

完成时间：2026-06-07

---

## 修改 / 新增的文件

### T-004 pycore + 工具链
- `pyproject.toml` — ruff / mypy / pytest 配置，范围限定 `backend/src` + `backend/tests`
- `backend/src/core/config.py` — ConfigManager + EnvConfigLoader，从 `backend/.env` 读取
- `backend/src/main.py` — 基于 `pycore.api.APIServer`，CORS 5175/5199
- `backend/.env.example` — 全部配置字段说明
- `backend/.env` — 本地开发配置（gitignore）

### T-005 SQLite 数据库
- `backend/src/db/models.py` — Task / Message / OutlinePage / Slide / EvidenceSource / UploadedFile / TaskPlanStep / Settings
- `backend/src/db/session.py` — 异步引擎与会话，SQLite 绝对路径解析
- `backend/scripts/init_db.py` — 建表 + settings seed + 创建 uploads/
- `backend/scripts/__init__.py` — 支持 `python -m scripts.init_db` 启动

### T-006 依赖注入 + 健康检查
- `backend/src/api/deps.py` — get_db / get_settings（无认证依赖）
- `backend/src/api/routers/health.py` — GET /api/health
- `backend/tests/conftest.py` — 内存测试库 + dependency_overrides 隔离
- `backend/tests/test_health.py` — 健康检查单元测试
- `backend/tests/test_db_models.py` — ORM 表结构测试

### 其他
- `.gitignore` — 忽略 `backend/data/`、`backend/uploads/`、`backend/.env`

---

## 验收对照

| 任务 | 验收项 | 状态 |
|------|--------|------|
| T-004 | main.py 使用 APIServer | ✅ |
| T-004 | config.py 使用 ConfigManager，无硬编码密钥 | ✅ |
| T-004 | pyproject.toml 工具链 | ✅ |
| T-004 | CORS 5175/5199 | ✅ |
| T-005 | 8 张业务表（含 plan_steps） | ✅ |
| T-005 | init_db 创建 app.db + settings seed | ✅ |
| T-005 | uploads/ 目录创建 | ✅ |
| T-006 | deps.py get_db + get_settings | ✅ |
| T-006 | GET /api/health 统一响应格式 | ✅ |
| T-006 | uvicorn 8099 短时启动验证 | ✅ |

---

## 质量门禁

- `$PY -m ruff check backend/src backend/tests` ✅
- `$PY -m mypy backend/src backend/tests` ✅
- `$PY -m pytest backend/tests` ✅（2 passed；pytest 后业务库 settings seed 仍为 1 条）

---

## 启动与初始化命令

```powershell
# 初始化数据库（在 backend/ 目录）
$env:PYTHONPATH = ".."
$PY -m scripts.init_db

# 启动后端（Agent 验证端口 8099）
cd backend
$env:PYTHONPATH = ".."
$PY -m uvicorn src.main:app --host 127.0.0.1 --port 8099
```

健康检查：`GET http://127.0.0.1:8099/api/health`

---

## 说明

- 业务 API（tasks/messages/settings 等）未实现，留给 T-007+
- API Key 仅配置于 `backend/.env`，未写入任何 `.md` / `.json` 产物
- `init_db.py` 推荐使用 `$PY -m scripts.init_db`（`PYTHONPATH=..`），与 uvicorn 启动方式一致

---

**本功能已完成，等待 Orchestrator 调度 Tester 验证。**
