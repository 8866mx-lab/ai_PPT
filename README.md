# ai_PPT

用自然语言生成 HTML 幻灯片的 Agent 工作台。输入主题或需求后，系统会澄清意图、联网调研、规划任务、配图并逐页生成可预览的 HTML 幻灯片。

竞品参考方向：Genspark、天工、Kimi 等；交互上借鉴 Anygen 式澄清体验，产物以 **HTML 渲染 + 源码双视图** 呈现。

## 核心能力

- **需求澄清**：多轮引导、思考过程展示、智能默认与确认卡片
- **Agent Timeline**：中栏实时展示 Coordinator / Planner / Executor / Verifier 的执行过程（计划卡、搜索、阅读、演示、校验事件）
- **联网检索**：调用博查 API 补充事实与素材
- **AI 配图**：支持豆包等图像模型生成页内配图
- **逐页生成**：大纲确认后按页生成 HTML，右侧 16:9 预览
- **校验与重试**：Verifier 检测空页、损坏 HTML 等问题并触发修复

## 架构概览

采用 **Coordinator → Planner → Executor → Verifier（C→P→E→V）** 四角色架构，由 **LangGraph** 编排执行图，状态持久化到 SQLite checkpoint。

```mermaid
flowchart LR
    User[用户输入] --> Coordinator
    Coordinator -->|需澄清| Clarify[澄清门禁]
    Clarify --> Coordinator
    Coordinator --> Planner
    Planner --> Executor
    Executor --> Verifier
    Verifier -->|通过| Executor
    Verifier -->|失败| Planner
    Executor --> Slides[HTML 幻灯片]
```

详细设计见 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)。

## 技术栈

| 层 | 选型 |
|----|------|
| 前端 | React 18 · TypeScript · Vite · Ant Design · Zustand |
| 后端 | Python 3.11+ · FastAPI · SQLAlchemy (async) · SQLite |
| Agent | LangGraph · LangChain Core |
| 通信 | REST API · SSE 实时流 |

## 环境要求

- Python 3.11+（推荐 3.11 或 3.12）
- Node.js 18+
- npm 9+

## 快速开始

### 1. 克隆仓库

```bash
git clone https://github.com/8866mx-lab/ai_PPT.git
cd ai_PPT
```

### 2. 安装依赖

**后端：**

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

或在项目根目录使用 uv：

```bash
uv sync
```

**前端：**

```bash
cd frontend
npm install
```

### 3. 配置环境变量

```bash
cd backend
copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux
```

编辑 `backend/.env`，填入 API Key：

| 变量 | 说明 |
|------|------|
| `LLM_API_KEY` | 主 LLM（默认 Kimi，可改 `LLM_PROVIDER`） |
| `IMAGE_API_KEY` | 配图模型（默认豆包 Seedream） |
| `SEARCH_API_KEY` | 博查联网检索 |
| `APP_PORT` | 后端端口，开发默认 `8099` |

Key 缺失时系统会降级运行（占位内容），不会崩溃。

### 4. 启动服务

**Windows（推荐）：** 在项目根目录执行

```powershell
.\scripts\dev\restart-all.ps1
```

**手动启动：**

```bash
# 终端 1 — 后端
cd backend
export PYTHONPATH=.:..          # Windows: set PYTHONPATH=.;..
python -m uvicorn src.main:app --host 127.0.0.1 --port 8099

# 终端 2 — 前端
cd frontend
export VITE_BACKEND_PROXY_TARGET=http://localhost:8099
npm run dev
```

### 5. 访问应用

| 服务 | 地址 |
|------|------|
| 前端 | http://127.0.0.1:5175 |
| 后端健康检查 | http://127.0.0.1:8099/api/health |

## 开发脚本

Windows PowerShell 一键脚本位于 `scripts/dev/`：

| 命令 | 作用 |
|------|------|
| `.\scripts\dev\restart-all.ps1` | 重启前后端 |
| `.\scripts\dev\restart-backend.ps1` | 仅重启后端 |
| `.\scripts\dev\restart-frontend.ps1` | 仅重启前端 |
| `.\scripts\dev\stop-all.ps1` | 停止前后端 |

详见 [`scripts/dev/README.md`](scripts/dev/README.md)。

## 质量检查

```bash
# 后端测试
cd backend
export PYTHONPATH=.:..
python -m pytest tests

# 前端测试
cd frontend
npm test

# 前端构建
npm run build
```

## 项目结构

```text
ai_PPT/
├── backend/                 # FastAPI 后端
│   ├── src/
│   │   ├── api/             # REST 路由
│   │   ├── services/        # 业务服务（pipeline、verifier 等）
│   │   └── workflow/        # LangGraph 编排（C→P→E→V）
│   ├── tests/
│   └── .env.example
├── frontend/                # React 前端
│   └── src/
│       ├── components/      # UI 组件（含 agent-timeline）
│       ├── pages/           # 页面
│       ├── services/        # API / SSE / workflow
│       └── stores/          # Zustand 状态
├── docs/                    # PRD、架构、启动指南
├── scripts/dev/             # 本地开发脚本
└── shared/                  # 前后端共享定义
```

## 文档

| 文档 | 说明 |
|------|------|
| [`docs/PRD.md`](docs/PRD.md) | 产品需求文档 |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Agent 架构与 LangGraph 设计 |
| [`docs/STARTUP.md`](docs/STARTUP.md) | 详细安装与启动说明 |
| [`docs/CLARIFY_PROMPTS.md`](docs/CLARIFY_PROMPTS.md) | 澄清阶段提示词说明 |

## 注意事项

- `backend/.env`、数据库文件、上传目录已在 `.gitignore` 中，不会提交到仓库
- 克隆后需自行复制 `.env.example` 为 `.env` 并配置 Key
- 当前 MVP 聚焦 HTML 在线预览，暂不支持 PPTX 导出
- 业务代码均在本仓库内，`.sdd/` 目录存放开发过程记录与测试报告

## License

暂未指定开源协议。如需二次分发或商用，请联系仓库维护者。
