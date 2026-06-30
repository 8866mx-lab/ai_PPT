# 开发计划

> 设计阶段与开发阶段的衔接文件。所有开发进度以本文件为准。

## 一、功能清单总览

| 序号 | 功能名称 | 一句话描述 | 对应页面 | 优先级 | 状态 |
|------|---------|-----------|---------|--------|------|
| F01 | 新建任务 | 创建空白 PPT 任务 | 工作台侧栏 | MVP | 待开发 |
| F02 | 任务列表 | 展示历史任务与状态 | 工作台侧栏 | MVP | 待开发 |
| F03 | 删除任务 | 删除指定任务 | 工作台侧栏 | MVP | 待开发 |
| F04 | 会话搜索 | 本地过滤任务标题 | 工作台侧栏 | MVP | 待开发 |
| F05 | 对话输入 | 用户发送需求与修改指令 | P02 中栏 | MVP | 待开发 |
| F06 | 文件上传 | 上传 PDF/Word/TXT/图片 | P02 中栏 | MVP | 待开发 |
| F07 | Agent 主流程 | 理解→澄清→规划→素材→大纲→确认→生成 | P02 中栏 | MVP | 待开发 |
| F08 | 大纲编辑确认 | 树形编辑 + 确认大纲门禁 | P02 中栏 | MVP | 待开发 |
| F09 | 逐页幻灯片预览 | 右栏卡片列表 16:9 预览 | P02 右栏 | MVP | 待开发 |
| F10 | 逐页 HTML 代码 | 每页独立代码 Tab + 复制 | P02 右栏 | MVP | 待开发 |
| F11 | 局部重生成 | 对话触发单页重跑 | P02 中栏 | MVP | 待开发 |
| F12 | 顶栏步骤条 | 6 步宏观进度展示 | 工作台顶栏 | MVP | 待开发 |
| F13 | 系统设置 | LLM/配图/检索 API 配置 | P03 抽屉 | MVP | 待开发 |
| F14 | 健康检查 | 后端基础设施验收 | 后端 | MVP | 待开发 |

## 二、数据契约摘要

完整数据契约见 `PRD.md` 第 7 章。统一响应格式与接口字段以 `api-contracts.md` 为唯一权威源。

核心实体：`Task`、`Message`、`OutlinePage`、`Slide`、`EvidenceSource`、`UploadedFile`、`TaskPlanStep`、`Settings`。

## 二点五、外部服务与测试权限清单

| 服务 | 用途 | 配置项字段 | MVP 必需 | Tester 完整联调权限 | 缺失时策略 | 状态 |
|------|------|------------|----------|--------------------|------------|------|
| 百炼 LLM（默认，可切换 OpenAI/DeepSeek） | 理解、规划、归纳、大纲、Slide 拆解、HTML、Verifier、修改 | `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | 是 | 用户提供的测试 Key + 可调用额度 | Mock 占位 HTML，降级验收 | 已确认，Key 由用户提供 |
| 豆包配图（默认，可切换百炼） | 幻灯片配图生成 | `IMAGE_PROVIDER`, `IMAGE_API_KEY`, `IMAGE_MODEL` | 是 | 用户提供的测试 Key | 占位图，降级验收 | 已确认，Key 由用户提供 |
| 博查联网检索 | 素材收集阶段搜索 | `SEARCH_API_KEY` | 是 | 用户提供的测试 Key | 跳过检索，仅用上传文件 | 已确认，Key 由用户提供 |
| Embedding / Rerank | 无 | — | 否 | — | 不涉及 | 无 |
| 对象存储 | 本地 `uploads/` | — | 否 | 本地目录可写 | 本地文件系统 | 已确认 |

## 三、前端开发清单

### 前端技术选型

| 层级 | 选择 | 说明 |
|------|------|------|
| 框架 | React 18 | 业务 Web App |
| 语言 | TypeScript | 全量类型化 |
| 构建 | Vite | 开发代理 + 构建 |
| 路由 | react-router | `/` 工作台，`/workspace/:taskId` |
| 状态 | Zustand | 任务列表、当前任务、SSE 进度 |
| 请求 | Axios | 统一实例 + 拦截器 |
| 组件库 | Ant Design | 侧栏、抽屉、表单、Tree |
| 代码高亮 | react-syntax-highlighter | 右栏 HTML 代码块 |
| 工程化 | ESLint + Prettier + type-check + build | 自动验收 |

| 序号 | 页面/模块 | 涉及功能 | Mock 数据来源 | 状态 |
|------|----------|---------|--------------|------|
| FE01 | 工作台布局 | 三栏 Grid、顶栏步骤条 | api-contracts.md Task | 待开发 |
| FE02 | 侧栏任务列表 | F01-F04 | GET /api/tasks | 待开发 |
| FE03 | Task Stream | F05-F08、SSE 卡片 | messages/plan-steps/evidence/outline | 待开发 |
| FE04 | 幻灯片卡片列表 | F09-F10 | GET /api/tasks/{id}/slides | 待开发 |
| FE05 | 设置抽屉 | F13 | GET/PUT /api/settings | 待开发 |
| FE06 | Mock 层 | 全接口 Mock | api-contracts.md | 待开发 |

### 前端自动验收标准

- [ ] 布局与 `docs/prototypes/workspace-completed.html` 一致（三栏 + 逐页卡片 16:9）
- [ ] Mock 模式可走完：新建 → 对话 → 大纲确认 → 生成 → 预览/代码切换
- [ ] Mock 数据结构与 api-contracts.md 完全一致
- [ ] `npm run build` 通过

## 四、后端开发清单

| 序号 | 功能名称 | 依赖 | 对应接口 | 状态 |
|------|---------|------|---------|------|
| B00 | 基础设施 | 无 | GET /api/health | 待开发 |
| B01 | 任务 CRUD | B00 | tasks 系列 | 待开发 |
| B02 | 消息与文件 | B01 | messages, files | 待开发 |
| B03 | Agent 状态机 | B02 | messages + SSE stream | 待开发 |
| B04 | 大纲管理 | B03 | outline, outline/confirm | 待开发 |
| B05 | 幻灯片生成 | B04 | slides 系列 | 待开发 |
| B06 | 局部重生成 | B05 | slides/{index}/regenerate | 待开发 |
| B07 | 系统设置 | B00 | settings 系列 | 待开发 |
| B08 | LLM 适配层 | B07 | 内部服务 | 待开发 |
| B09 | 配图适配层 | B07 | 内部服务 | 待开发 |
| B10 | 博查检索适配 | B07 | 内部服务 | 待开发 |
| B11 | 文件解析 | B02 | 内部服务 | 待开发 |

### 后端任务验收规则

- 基于 `pycore` 脚手架，禁止重写 config/server/logger
- B00 验收：ruff/mypy 通过、`GET /api/health` 返回 200
- 业务任务验收：真实 API + 前端 `VITE_USE_MOCK=false` 联调
- 外部服务缺失时只能标记降级验收，不得宣称真实联调通过

## 五、功能详情（开发时逐个展开）

> 架构口径以 `docs/ARCHITECTURE.md` 为准。

### F07 Agent 主流程

- 当前：固定 WorkflowNode Pipeline + `orchestrator.py` 模块级编排（非独立 Planner 引擎）
- PEV 三角色为演进方向，见 `docs/ARCHITECTURE.md`
- 状态机驱动，SSE 推送 `task.snapshot` / `workflow` / `slide_progress` / `slide_ready`
- 大纲确认前顺序不可跳；确认后逐页生成

### F09-F10 右栏幻灯片卡片

- 垂直滚动卡片列表，每页独立预览/代码 Tab
- 预览区强制 16:9，右栏 Grid 占比 ≥ 1.4fr
- 代码块同宽同比例，支持复制

## 六、开发顺序建议

**阶段 1：前端 MVP（Mock）**

1. FE01 工作台布局 + FE02 侧栏
2. FE03 Task Stream + FE04 幻灯片卡片
3. FE05 设置抽屉 + FE06 Mock 层
4. 用户验收 UI/UX

**阶段 2：后端基础设施**

1. B00 pycore 初始化 + SQLite 模型
2. B01 任务 CRUD + B07 设置

**阶段 3：逐功能闭环**

1. B02 消息/文件 → B03 Agent 状态机（可先 Mock LLM）
2. B04 大纲 → B05 幻灯片生成 → B06 局部重生成
3. B08-B11 外部服务真实联调（需用户 Key）

**阶段 4：E2E 回归**

1. 完整流程：输入 → 澄清 → 大纲确认 → 生成 → 预览/代码 → 局部修改

## 七、C→P→E→V 迁移（2026-06-27 起）

> 口径：`docs/ARCHITECTURE.md` M1–M5。原 T-001~T-014 MVP 已全部 PASS；以下为架构升级增量。

| 阶段 | 内容 | 状态 |
|------|------|------|
| M1 | `agent.*` 事件 + Agent Timeline + 澄清历史保留 + PRD §3.2.1 交互 | **已完成** |
| M2 | LangGraph：`coordinator → clarify interrupt → planner` 图骨架 | **M2-002 已完成**（MemorySaver + interrupt_before；澄清提交 resume；`USE_LANGGRAPH=false` 默认） |
| M3 | Executor 环 + 搜索/阅读/演示事件收敛 | **已完成**（M3-001 后端环 + M3-002 presentation/UI） |
| M4 | Verifier 修复 replan | **已完成** |
| M5 | 下线 orchestrator 主路径 | **已完成**（LangGraph 为主路径；orchestrator 保留门禁/slide 段） |
