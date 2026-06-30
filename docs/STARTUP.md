# ai_PPT 启动指南

本文档说明如何在本地安装依赖、配置环境变量并启动前后端服务。

## 环境要求

- Python 3.11+（推荐 3.11 或 3.12）
- Node.js 18+
- npm 9+

## 1. 安装依赖

### 后端（Python）

在项目根目录 `Projects_Repo/1/` 下：

```bash
# 创建并激活虚拟环境（示例）
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 安装后端依赖
pip install -r backend/requirements.txt
```

或使用 uv（若项目已配置 `pyproject.toml` / `uv.lock`）：

```bash
uv sync
```

### 前端（Node）

```bash
cd frontend
npm install
```

## 2. 配置 `.env`

### 后端 `backend/.env`

复制示例文件并填入 API Key：

```bash
cd backend
copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux
```

主要变量：

| 变量 | 说明 |
|------|------|
| `LLM_PROVIDER` | LLM 提供商（bailian / openai / deepseek / kimi） |
| `LLM_API_KEY` | 主 LLM API Key |
| `LLM_BASE_URL` | LLM API 地址 |
| `LLM_MODEL` | 模型名称 |
| `IMAGE_PROVIDER` | 配图提供商（doubao / bailian） |
| `IMAGE_API_KEY` | 配图 API Key |
| `SEARCH_API_KEY` | 博查联网检索 Key |
| `APP_PORT` | 后端监听端口（用户验收默认 **8003**） |
| `DATABASE_URL` | SQLite 路径，默认 `sqlite+aiosqlite:///./data/app.db` |

Key 缺失时系统会降级运行（占位内容），不会崩溃。

### 前端 `frontend/.env`

```env
VITE_API_BASE_URL=/api
VITE_USE_MOCK=false
VITE_BACKEND_PROXY_TARGET=http://localhost:8003
```

- `VITE_USE_MOCK=false`：全程走真实后端 API
- `VITE_BACKEND_PROXY_TARGET`：Vite 开发代理目标，用户验收端口为 **8003**

## 3. 初始化数据库（首次启动）

```bash
cd backend
set PYTHONPATH=..          # Windows CMD
# export PYTHONPATH=..     # macOS / Linux
python scripts/init_db.py
```

## 4. 启动后端（端口 8099 / 验收 8003）

日常开发默认与 `backend/.env`、`frontend/.env` 一致：**8099**。

### 一键重启（推荐，Windows PowerShell）

在项目根目录 `Projects_Repo/1/`：

```powershell
.\scripts\dev\restart-backend.ps1          # 仅后端（默认 8099）
.\scripts\dev\restart-frontend.ps1         # 仅前端（默认 5175）
.\scripts\dev\restart-all.ps1              # 前后端一起重启
```

说明见 **`scripts/dev/README.md`**。

### 手动启动

用户门禁验收环境（端口 **8003**）：

```bash
cd backend
set PYTHONPATH=..
set APP_PORT=8099
python -m uvicorn src.main:app --host 127.0.0.1 --port 8099
```

验收端口 8003 时将 `8099` 改为 `8003`。

```bash
cd backend
set PYTHONPATH=..
set APP_PORT=8003
python -m uvicorn src.main:app --host 127.0.0.1 --port 8003
```

验证：

```bash
curl http://127.0.0.1:8003/api/health
```

应返回 `{"code":200,...,"data":{"status":"ok",...}}`。

## 5. 启动前端（端口 5175）

`vite.config.ts` 已固定 `port: 5175`，一般直接：

```bash
cd frontend
npm run dev
```

或 `.\scripts\dev\restart-frontend.ps1`。

手动指定代理时：

```bash
cd frontend
set VITE_BACKEND_PROXY_TARGET=http://localhost:8003
npm run dev -- --host 127.0.0.1 --port 5175
```

浏览器访问：**http://localhost:5175**

## 6. Agent 自动验证端口（可选）

SDD Agent / CI 默认使用：

- 后端：`8099`
- 前端：`5199`
- 前端 `.env` 中 `VITE_BACKEND_PROXY_TARGET=http://localhost:8099`

## 7. 生产构建

```bash
cd frontend
npm run build
```

构建产物位于 `frontend/dist/`。

## 8. 质量检查

```bash
# 后端（在 backend/ 目录，PYTHONPATH=..）
python -m pytest tests
python -m ruff check src tests
python -m mypy src tests
```
