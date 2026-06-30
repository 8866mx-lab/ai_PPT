# ai_PPT

AI 幻灯片生成工作台。用自然语言描述你的主题或需求，系统会自动澄清意图、检索资料、规划内容，并逐页生成可直接预览的 HTML 幻灯片。

## 你能做什么

- 输入主题或大纲，通过对话完成需求澄清
- 自动联网检索，补充事实与参考素材
- AI 生成配图，嵌入幻灯片页面
- 确认大纲后逐页生成 HTML，右侧实时 16:9 预览
- 同时查看渲染效果与 HTML 源码
- 管理历史任务，随时继续编辑与生成

## 使用流程

```text
输入需求 → 澄清确认 → 生成大纲 → 确认主题 → 逐页生成 → 预览与调整
```

中栏以对话时间线展示 Agent 的执行过程：任务计划、搜索来源、内容整理、页面生成与质量校验，全程可见。

## 界面说明

| 区域 | 功能 |
|------|------|
| 左侧栏 | 新建任务、搜索与切换历史会话 |
| 中栏 | 对话流与 Agent 执行时间线 |
| 右栏 | 幻灯片预览 / HTML 源码 |
| 设置 | 配置 LLM、配图与检索 API Key |

## 技术栈

| 层 | 选型 |
|----|------|
| 前端 | React · TypeScript · Vite · Ant Design |
| 后端 | Python · FastAPI · SQLite |
| Agent | LangGraph 编排，支持联网检索与自动校验 |

## 环境要求

- Python 3.11+
- Node.js 18+
- npm 9+

## 快速开始

### 1. 克隆并安装

```bash
git clone https://github.com/8866mx-lab/ai_PPT.git
cd ai_PPT
```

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

**前端：**

```bash
cd frontend
npm install
```

### 2. 配置 API Key

```bash
cd backend
copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux
```

编辑 `backend/.env`：

| 变量 | 说明 |
|------|------|
| `LLM_API_KEY` | 主语言模型（默认 Kimi） |
| `IMAGE_API_KEY` | 配图模型（默认豆包 Seedream） |
| `SEARCH_API_KEY` | 联网检索（博查） |

### 3. 启动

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

Windows 用户也可在项目根目录执行 `.\scripts\dev\restart-all.ps1` 一键启动。

### 4. 打开应用

浏览器访问：**http://127.0.0.1:5175**

## License

暂未指定开源协议。如需二次分发或商用，请联系仓库维护者。
