# ai_PPT 产品需求文档（PRD 定稿）

> 阶段 C 定稿 · 基于阶段 R 需求对齐、竞品调研、B2 原型确认

---

## 1. 背景与调研结论

### 1.1 项目目标

让用户用自然语言描述需求，由 AI Agent 自动生成结构清晰、视觉专业的 HTML 幻灯片，将「从想法到可演示」的时间从数小时压缩到数分钟。

### 1.2 目标用户

职场人士、学生、自媒体、企业团队；B 端 + C 端均覆盖。优先场景：**工作汇报**、**课程讲义**。

### 1.3 竞品参考方向

- **主参考**：Genspark AI Slides — 对话驱动、Guide 式澄清、联网调研、大纲确认、对话精修
- **辅助**：天工（Agent 进度可视化、HTML 生成路径）、Kimi（场景化入口、大纲编辑）
- **差异化**：Planner-Executor-Verifier 架构；每页 HTML 代码 + 渲染双视图；MVP 不做 PPTX 导出

### 1.4 技术栈

| 层 | 选型 |
|----|------|
| 前端 | React + TypeScript + Vite + Ant Design |
| 后端 | Python 3.11+ / FastAPI / PyCore |
| 存储 | SQLite（本地单用户） |
| Agent 架构 | Planner – Executor – Verifier |

---

## 2. 页面清单与跳转逻辑

### 2.1 页面清单

| 序号 | 页面名称 | 页面类型 | 可见角色 | 入口来源 | 跳转去向 |
|------|---------|---------|---------|---------|---------|
| P01 | 任务列表页 | 列表页 | 本地用户 | 直接访问 / 顶栏「首页」 | P02 |
| P02 | PPT 生成工作区 | 对话+工作区复合页 | 本地用户 | P01 新建 / 点击任务 | P01 |
| P03 | 系统设置页 | 表单页 | 本地用户 | 顶栏「设置」 | P01 / 上一页 |

### 2.2 P02 内嵌视图

| 视图 | 说明 |
|------|------|
| V02-1 任务进度 | Agent 分阶段执行状态 |
| V02-2 大纲编辑 | 页面结构树，含「确认大纲」 |
| V02-3 幻灯片预览 | 右栏逐页卡片列表，每页独立预览/代码 Tab（16:9） |

### 2.3 页面跳转图

```text
直接访问 → P01 任务列表页
              ├─ [+ 新建任务] ──→ P02（新任务）
              ├─ 点击任务卡片 ──→ P02（继续）
              └─ 顶栏「设置」──→ P03

P02：顶栏「返回列表」→ P01；内部 Tab：任务进度 ↔ 大纲编辑 ↔ 幻灯片预览
```

### 2.4 全局布局（B1 对齐 Figma 修订）

采用**单页三栏工作台**（详见 `docs/prototypes/README.md`）：

| 区域 | 职责 | PRD 映射 |
|------|------|---------|
| 左侧栏 240px | + New Chat、搜索会话、历史列表、用户入口 | P01 能力内嵌 |
| 顶栏 | 当前任务标题 + 6 步宏观进度条 | P02 流程可视化 |
| 中栏 Task Stream | Agent 阶段卡片、大纲确认、底部输入 | P02 · V02-1 / V02-2 |
| 右栏（≥1.4fr） | 逐页卡片列表，每页预览/代码 Tab，16:9 画布 | P02 · V02-3 |
| 设置抽屉 480px | API 配置 | P03 |

> P01 不再独立成页；功能编号 F-01-xx 不变，交互收敛至左侧栏。

---

## 3. 主要功能定义与分析

### 3.1 页面：P01 任务列表页

#### 功能清单

| 功能编号 | 功能名称 | 一句话描述 | 用户可感知的完成标准 |
|---------|---------|-----------|-------------------|
| F-01-01 | 新建任务 | 创建空白 PPT 生成任务 | 点击后进入 P02 空白对话区 |
| F-01-02 | 任务列表展示 | 展示本地历史任务 | 显示任务卡片（标题、场景、状态、时间） |
| F-01-03 | 打开历史任务 | 继续编辑已有任务 | 进入 P02 恢复对话与进度 |
| F-01-04 | 删除任务 | 移除不需要的任务 | 删除后卡片消失 |

#### 功能边界

| 功能编号 | 包含 | 不包含 |
|---------|------|--------|
| F-01-01 | 创建并跳转 | 模板库选择 |
| F-01-02 | 倒序列表、状态展示 | 搜索、筛选、分页 |
| F-01-03 | 恢复对话、大纲、幻灯片 | 多任务并行 |
| F-01-04 | 单条删除 + 二次确认 | 批量删除、回收站 |

---

### 3.2 页面：P02 PPT 生成工作区

#### 主流程（权威版本）

```text
用户输入
  ↓
任务理解 / 模式识别
  ↓
需求澄清（只问关键缺口）
  ↓
Planner 初步规划任务
  ↓
联网检索 / 文件解析 / 素材收集
  ↓
信息整理 + 证据归纳
  ↓
生成大纲 / 页面结构
  ↓
【用户确认大纲】  ← 唯一门禁
  ↓
Slide Planner 逐页拆解
  ↓
配图生成 / 图表生成 / 素材匹配
  ↓
HTML 代码生成
  ↓
Verifier 校验
  ↓
渲染预览（代码 + 渲染双视图）
  ↓
用户对话式修改 → 局部重生成
```

#### 功能清单

| 功能编号 | 功能名称 | 一句话描述 | 用户可感知的完成标准 |
|---------|---------|-----------|-------------------|
| F-02-01 | 对话输入 | 用户描述 PPT 需求 | 输入框发送后左侧出现用户气泡 |
| F-02-02 | 文件上传 | 上传参考文档 | 支持 PDF/Word/TXT/图片，显示已上传列表 |
| F-02-03 | 任务理解 | 识别任务类型与场景 | Agent 明确场景（汇报/课件） |
| F-02-04 | 需求澄清 | 只追问关键缺口 | 针对受众、页数、风格提问，≤3 轮 |
| F-02-05 | Planner 初步规划 | 输出任务计划清单 | 进度面板显示待办列表 |
| F-02-06 | 素材收集 | 联网检索 + 文件解析 | 显示检索摘要、解析文件数 |
| F-02-07 | 证据归纳 | 整理关键信息 | 展示要点列表 + 来源标注 |
| F-02-08 | 大纲生成与编辑 | 生成页面结构 | 大纲 Tab 出现树形结构，可拖拽/增删 |
| F-02-09 | 大纲确认 | 用户确认后开始生成 | 点击「确认大纲」后进入逐页流程 |
| F-02-10 | Slide Planner 逐页拆解 | 按页输出内容方案 | 每页有标题、要点、布局意图 |
| F-02-11 | 配图/图表/素材匹配 | 为每页匹配视觉素材 | 每页关联配图或图表资源 |
| F-02-12 | HTML 代码生成 | 生成幻灯片 HTML | 每页产出 HTML 片段 |
| F-02-13 | Verifier 校验 | 自动质量检查 | 不合格页标记并重试 |
| F-02-14 | 幻灯片预览 | 逐页卡片预览 + 代码 | 右栏垂直卡片，每页 16:9 预览/代码 Tab + 复制 |
| F-02-15 | 对话式局部修改 | 按指令修改指定页 | 说「改第 3 页」后该页重跑 10→13 |
| F-02-16 | 工作区 Tab 切换 | 三视图切换 | 切换进度/大纲/预览 Tab |

#### 任务进度面板可见阶段

```text
① 任务理解 → ② 需求澄清 → ③ Planner 规划 → ④ 素材收集
→ ⑤ 证据归纳 → ⑥ 大纲生成 → ⏸ 等待确认
→ ⑦ Slide 逐页拆解 → ⑧ 配图/图表 → ⑨ HTML 生成
→ ⑩ Verifier → ✓ 完成
```

#### 功能边界

| 功能编号 | 包含 | 不包含 |
|---------|------|--------|
| F-02-01 | 文字输入、对话历史 | 语音输入 |
| F-02-02 | PDF/Word/TXT/图片，单任务 ≤5 文件 | 视频、Excel、PPT 解析 |
| F-02-03 | 识别汇报/课件场景 | 自定义场景模板 |
| F-02-04 | 追问受众、页数、风格、重点 | 反复追问已知信息 |
| F-02-05 | 输出结构化任务计划 | 展示内部推理链 |
| F-02-06 | 博查 API 检索 + 文件解析 | URL 爬取 |
| F-02-07 | 要点提炼 + 来源标注 | 深度数据分析 |
| F-02-08 | 树形编辑：拖拽、增删、改标题 | 富文本正文编辑 |
| F-02-09 | 一次性确认门禁 | 确认后重新编辑大纲（V2） |
| F-02-10 | 逐页内容方案与布局意图 | 直接生成 HTML |
| F-02-11 | 豆包/百炼配图；简单图表 | 复杂动画、交互图表 |
| F-02-12 | 16:9 HTML 幻灯片片段 | PPTX/PDF |
| F-02-13 | 页数、非空、图片可加载检查 | 美学评分 |
| F-02-14 | 逐页卡片、预览/代码 Tab、复制 HTML | 全屏放映、HTML 下载 |
| F-02-15 | 按页码局部重生成 | 可视化拖拽编辑 |
| F-02-16 | 手动 + 关键阶段自动跳转 Tab | — |

---

### 3.3 页面：P03 系统设置页

| 功能编号 | 功能名称 | 一句话描述 | 用户可感知的完成标准 |
|---------|---------|-----------|-------------------|
| F-03-01 | LLM 配置 | 配置主 LLM | 可选百炼/OpenAI/DeepSeek，填 base_url/model/key |
| F-03-02 | 配图模型配置 | 配置图片生成 | 可选豆包/百炼，填 api_key/model |
| F-03-03 | 检索 API 配置 | 配置联网检索 | 填写博查 API Key |
| F-03-04 | 配置保存与校验 | 保存并测试 | 保存成功提示，可测试连通性 |

---

## 4. Mission、Persona、版本规划

### 4.1 Mission

让各类用户用自然语言快速生成专业 HTML 幻灯片，全流程 Agent 驱动、过程透明、结果可验证。

### 4.2 Persona

| 角色 | 场景 | 诉求 |
|------|------|------|
| 职场人士 | 季度汇报、项目复盘 | 快速、有据、专业 |
| 学生/教师 | 课程讲义、答辩 | 结构清晰、配图辅助 |
| 自媒体 | 知识分享 | 视觉好看 |
| 企业团队 | 内部培训 | 流程透明、质量稳定 |

### 4.3 关键业务规则

| 规则 | 说明 |
|------|------|
| BR-01 | 大纲确认前：理解→澄清→Planner 规划→检索/解析→证据归纳→大纲，顺序不可跳 |
| BR-02 | 大纲确认后：Slide 逐页→配图/图表/素材→HTML→Verifier，顺序不可跳 |
| BR-03 | 配图/图表/素材在 HTML 生成之前完成 |
| BR-04 | 大纲确认是唯一用户门禁 |
| BR-05 | 澄清 ≤3 轮，只问关键缺口 |
| BR-06 | 默认页数上限 10 页 |
| BR-07 | 局部重生成重跑 Slide 逐页→配图→HTML→Verifier（仅目标页） |
| BR-08 | API Key 仅存本地 `.env` |
| BR-09 | 任务数据本地 SQLite 持久化 |

### 4.4 V1 / MVP

| 页面 | 包含 | 排除 | 理由 |
|------|------|------|------|
| P01 | F-01-01~04 | 搜索/筛选/批量删除 | 单用户任务量有限 |
| P02 | F-02-01~16 核心链路 | 语音、URL 爬取、Excel/PPT 解析、全屏、下载 | 聚焦主流程跑通 |
| P03 | F-03-01~04 | 多检索源切换 | MVP 固定博查 |

### 4.5 V2+

| 功能 | 版本 | 理由 |
|------|------|------|
| HTML/PPT/PDF 导出 | V1.1 | 需转换库 |
| 全屏放映 | V1.1 | 前端增强 |
| 大纲确认后重新编辑 | V1.2 | 增量同步复杂 |
| URL 链接解析 | V1.2 | 合规与反爬 |
| Excel/PPT 解析 | V1.5 | 专用解析库 |
| 多用户登录 + 云端 | V2.0 | 需账号体系 |
| 可视化拖拽编辑 | V2.0 | 编辑器成本高 |
| 模板库/品牌风格 | V2.0 | 需模板管理 |
| Tavily/Serper 检索切换 | V2.0 | MVP 博查够用 |

---

## 5. 复杂链路与关键实现思路（A4）

### 5.1 Agent 主链路（P02）

- **触发场景**：用户在 P02 发送首条消息或上传文件
- **架构**：Planner – Executor – Verifier
  - **Planner**：任务理解、初步规划、Slide 逐页拆解
  - **Executor**：检索、文件解析、证据归纳、配图、HTML 生成
  - **Verifier**：每页 HTML 生成后校验，失败则 Executor 重试（最多 2 次）
- **编排方式**：后端状态机驱动，每阶段写入 `task.stage`，前端轮询或 SSE 推送进度
- **大纲门禁**：`stage = awaiting_outline_confirm` 时暂停，用户确认后流转至 `slide_planning`

### 5.2 任务理解与澄清

- **实现**：LLM + 结构化输出（`TaskUnderstanding`：scene_type, audience, page_count, style, gaps[]）
- **澄清策略**：仅当 `gaps` 非空时追问，累计 ≤3 轮

### 5.3 Planner 初步规划

- **实现**：LLM 输出 `TaskPlan`（steps[]: {id, name, description, status}）
- **前端**：V02-1 任务进度 Tab 渲染 steps 列表

### 5.4 素材收集

- **联网检索**：调用博查 API，`httpx.AsyncClient(trust_env=False)`，返回摘要 + 来源 URL
- **文件解析**：
  - PDF：`pypdf` 或 `pdfplumber`
  - Word：`python-docx`
  - TXT：直接读取
  - 图片：OCR 可选（V2），MVP 仅作配图参考元数据
- **存储**：解析结果写入 `task.evidence_sources[]`

### 5.5 证据归纳

- **实现**：LLM 读取检索摘要 + 文件解析结果，输出 `EvidenceSummary`（points[]: {text, source, confidence}）
- **前端**：对话区或进度面板展示要点卡片

### 5.6 大纲生成

- **实现**：LLM 输出 `Outline`（pages[]: {index, title, bullet_points[]}）
- **前端**：V02-2 树形编辑器，用户可拖拽/增删后提交确认

### 5.7 Slide Planner 逐页拆解（确认后）

- **实现**：逐页调用 LLM，输入大纲页 + 证据，输出 `SlidePlan`（layout_type, content_blocks[], visual_hints[]）
- **顺序**：按页 index 串行或有限并行（≤3 并发）

### 5.8 配图 / 图表 / 素材匹配

- **配图**：根据 `visual_hints` 调用豆包/百炼 Image API，返回图片 URL 或 base64，存本地 `uploads/`
- **图表**：数据类页面用 LLM 生成 Chart.js / ECharts 配置 JSON
- **素材匹配**：优先用户上传图片，其次生成配图，最后检索缩略图（V2）
- **输出**：`SlideAssets`（images[], chart_config?, matched_files[]）

### 5.9 HTML 代码生成

- **实现**：LLM 输入 `SlidePlan` + `SlideAssets`，输出单页 HTML 片段（内联 CSS，16:9 容器）
- **约束**：system prompt 限定幻灯片 DOM 结构，便于 Verifier 解析

### 5.10 Verifier 校验

- **规则检查**（无需 LLM）：
  - HTML 可解析、非空
  - 包含标题元素
  - 图片 src 可访问
  - 页码与大纲一致
- **LLM 辅助**（可选）：内容是否与大纲要点匹配
- **失败策略**：回退到 Slide Planner 或 HTML 生成重试，最多 2 次

### 5.11 对话式局部修改

- **实现**：LLM 解析用户意图 → 定位 `target_page_index` → 重跑 5.7→5.10（仅该页）
- **上下文**：携带该页当前 HTML + 用户修改指令

### 5.12 本地持久化

- **SQLite 表**：tasks, messages, outline_pages, slides, evidence_sources, uploaded_files, settings
- **文件**：`uploads/{task_id}/` 存上传文件与生成图片

---

## 6. AI 功能配置

### 6.1 AI 参与功能

| 阶段 | AI 角色 |
|------|---------|
| 任务理解 / 澄清 | LLM 识别场景、追问缺口 |
| Planner 规划 | LLM 生成任务计划 |
| 证据归纳 | LLM 提炼要点 |
| 大纲生成 | LLM 生成页面结构 |
| Slide 逐页拆解 | LLM 生成每页方案 |
| 配图 | Image API 生成插图 |
| HTML 生成 | LLM 生成代码 |
| Verifier | 规则 + LLM 辅助 |
| 局部修改 | LLM 解析意图 + 重生成 |

### 6.2 AI 默认配置

| 项 | 配置 |
|----|------|
| 主 LLM | 百炼 / OpenAI / DeepSeek 可切换，`.env` 配置 |
| 配图 | 豆包 / 百炼 可切换 |
| 检索 | 博查 API |
| Key 来源 | 用户提供 |
| Embedding / Rerank | MVP 不涉及 RAG，无 |
| 输出格式 | JSON 结构化 + HTML 字符串 |
| 自动执行边界 | 大纲确认后全自动 |
| 必须用户确认 | 仅大纲确认 |
| 必须追问 | 受众/页数/风格/主题不明确时 |
| 材料状态 | 提示词/意图体系使用默认配置，PRD 标注可修改 |

---

## 7. 数据契约确认清单（A5）

### 7.1 任务状态流转

- [x] `created`：任务已创建，未开始
- [x] `understanding`：任务理解中
- [x] `clarifying`：需求澄清中
- [x] `planning`：Planner 规划中
- [x] `collecting`：素材收集中
- [x] `summarizing`：证据归纳中
- [x] `outlining`：大纲生成中
- [x] `awaiting_outline_confirm`：等待用户确认大纲
- [x] `slide_planning`：Slide 逐页拆解中
- [x] `asset_matching`：配图/图表/素材匹配中
- [x] `generating_html`：HTML 生成中
- [x] `verifying`：Verifier 校验中
- [x] `completed`：生成完成
- [x] `regenerating`：局部重生成中
- [x] `failed`：失败（可重试）

### 7.2 场景类型枚举

- [x] `work_report`：工作汇报
- [x] `course_lecture`：课程讲义
- [x] `general`：通用（默认）

### 7.3 任务实体（Task）

- [x] `id`（uuid）、`title`（string）、`scene_type`（enum）、`status`（enum）
- [x] `page_count`（int，默认 10）、`style`（string）、`audience`（string）
- [x] `created_at`、`updated_at`（datetime）

### 7.4 对话消息（Message）

- [x] `id`、`task_id`、`role`（user / assistant / system）、`content`（text）
- [x] `created_at`（datetime）

### 7.5 大纲页（OutlinePage）

- [x] `id`、`task_id`、`index`（int）、`title`（string）
- [x] `bullet_points`（string[]）、`sort_order`（int）

### 7.6 幻灯片（Slide）

- [x] `id`、`task_id`、`index`（int）、`html_code`（text）
- [x] `slide_plan`（json）、`assets`（json）、`verify_status`（pass / fail / pending）
- [x] `created_at`、`updated_at`

### 7.7 证据来源（EvidenceSource）

- [x] `id`、`task_id`、`type`（web_search / file_parse）、`title`、`summary`（text）
- [x] `source_url`（string?）、`file_path`（string?）

### 7.8 上传文件（UploadedFile）

- [x] `id`、`task_id`、`filename`、`file_path`、`mime_type`、`size_bytes`

### 7.9 任务计划步骤（TaskPlanStep）

- [x] `id`、`task_id`、`step_index`、`name`、`description`、`status`（pending / running / done / failed）

### 7.10 系统设置（Settings）

- [x] `llm_provider`（bailian / openai / deepseek）
- [x] `llm_base_url`、`llm_model`、`llm_api_key`（加密存储）
- [x] `image_provider`（doubao / bailian）、`image_api_key`、`image_model`
- [x] `search_api_key`（博查）

### 7.11 权限角色

- [x] MVP 仅本地单用户，无角色区分

### 7.12 统一响应格式

- [x] 成功：`{"code": 200, "message": "success", "data": { ... }}`
- [x] 错误：`{"code": <错误码>, "message": "<描述>", "data": null}`
- [x] 分页：`{"code": 200, "data": {"items": [...], "total": N, "page": 1, "page_size": 20}}`

### 7.13 HTTP 状态码

- [x] 200 成功 / 400 参数错误 / 401 未认证 / 403 无权限 / 404 不存在 / 500 内部错误

---

## 8. 外部依赖与配置草稿（A5-3）

| 依赖 | 用途 | 关键配置字段 | Key/账号来源 | 存放位置 | 缺失时策略 | 状态 |
|------|------|-------------|-------------|----------|-----------|------|
| LLM（百炼/OpenAI/DeepSeek） | 理解、规划、归纳、大纲、Slide 拆解、HTML 生成、Verifier 辅助、对话修改 | `LLM_PROVIDER` `LLM_API_KEY` `LLM_BASE_URL` `LLM_MODEL` | 用户提供 | `backend/.env` | Mock（返回占位 HTML） | 已确认，开发前提供 Key |
| 配图（豆包/百炼） | 幻灯片配图生成 | `IMAGE_PROVIDER` `IMAGE_API_KEY` `IMAGE_MODEL` | 用户提供 | `backend/.env` | 使用占位图 | 已确认，开发前提供 Key |
| 联网检索（博查） | 素材收集阶段联网搜索 | `SEARCH_API_KEY` | 用户提供 | `backend/.env` | 跳过检索，仅用上传文件 | 已确认，开发前提供 Key |
| Embedding | 无 | — | — | — | — | 无（MVP 不涉及 RAG） |
| Rerank | 无 | — | — | — | — | 无 |
| 对象存储 | 无（MVP 本地文件） | — | — | `uploads/` 本地目录 | — | 无 |
| 支付/结算 | 无 | — | — | — | — | 无 |
| 短信/邮件/推送 | 无 | — | — | — | — | 无 |
| 第三方登录/SSO | 无 | — | — | — | — | 无 |
| 地图/定位/实名/风控 | 无 | — | — | — | — | 无 |

---

## 9. 阶段 A 确认记录

| 阶段 | 状态 | 确认时间 |
|------|------|---------|
| R0 需求对齐 | ✅ 已确认 | 2026-06-07 |
| R1/R2 竞品调研 | ✅ 已确认（Genspark 主导 + 融合） | 2026-06-07 |
| A1 页面清单 | ✅ 已确认 | 2026-06-07 |
| A2 功能定义 | ✅ 已确认（含流程修正） | 2026-06-07 |
| A3 版本规划 | ✅ 已确认 | 2026-06-07 |
| A5-3 外部依赖 | ✅ 已确认（LLM 百炼默认可切换 / 配图豆包默认可切换 / 检索博查 / Key 开发前提供） | 2026-06-07 |
| 阶段 A 总确认 | ✅ 已确认，进入阶段 B | 2026-06-07 |
| Figma 原型参考 | ✅ 已对齐截图 + Design Spec | 2026-06-07 |
| B1 Design Spec | ✅ 已确认 | 2026-06-07 |
| B2 HTML 原型 | ✅ 已确认（含逐页卡片 16:9 右栏） | 2026-06-07 |
| 阶段 C 定稿 | ✅ PRD + api-contracts + Plan | 2026-06-07 |

---

## 10. 阶段 C 定稿补充

### 10.1 路线图（终版）

MVP 聚焦单用户本地工具：三栏工作台 + Agent 全链路 + 逐页 16:9 预览/代码。V1.1 加导出与放映；V2.0 加账号与模板库。详见第 4.4、4.5 节。

### 10.2 技术架构蓝图

```text
┌─────────────────────────────────────────────────────────┐
│  Frontend (React + Vite + Ant Design + Zustand)         │
│  ├─ 工作台三栏布局                                       │
│  ├─ SSE 消费 Agent 进度                                  │
│  └─ 逐页 SlideCard 组件（预览 iframe + 代码高亮）        │
├─────────────────────────────────────────────────────────┤
│  Backend (FastAPI + PyCore)                             │
│  ├─ API 层：tasks / messages / outline / slides         │
│  ├─ Agent 编排：Planner / Executor / Verifier           │
│  ├─ 适配层：LLM / Image / Bocha Search                  │
│  └─ 存储：SQLite + uploads/ 本地文件                     │
└─────────────────────────────────────────────────────────┘
```

**部署方案：** 本地单机运行。`backend` 监听 8000，`frontend` Vite dev 5173 代理 `/api`。

### 10.3 原型说明

| 原型文件 | 对应界面 | 生产路由 |
|---------|---------|---------|
| `workspace-empty.html` | 空态工作区 | `/workspace/:id` status=created |
| `workspace-outlining.html` | 大纲确认 | status=awaiting_outline_confirm |
| `workspace-generating.html` | 生成中 | status=slide_planning~verifying |
| `workspace-completed.html` | 完成态 + 逐页卡片 | status=completed |
| 设置抽屉（各页内嵌） | P03 | 全局 Drawer |

原型路径：`docs/prototypes/`。打开方式见 `docs/prototypes/README.md`。

### 10.4 核心流程图

```mermaid
sequenceDiagram
    participant U as 用户
    participant FE as 前端
    participant API as 后端
    participant Agent as Agent编排
    participant LLM as LLM/配图/检索

    U->>FE: 输入需求 / 上传文件
    FE->>API: POST /messages
    API->>Agent: 启动状态机
    Agent->>LLM: 理解 + 澄清 + 规划
    Agent-->>FE: SSE status/plan_step
    Agent->>LLM: 检索 + 归纳 + 大纲
    Agent-->>FE: SSE + 大纲数据
    U->>FE: 确认大纲
    FE->>API: POST /outline/confirm
    loop 逐页生成
        Agent->>LLM: Slide拆解 + 配图 + HTML
        Agent->>Agent: Verifier
        Agent-->>FE: SSE slide_ready
    end
    U->>FE: 对话修改某一页
    FE->>API: POST /slides/{i}/regenerate
```

### 10.5 组件交互说明

| 模块 | 职责 | 调用关系 |
|------|------|---------|
| `TaskSidebar` | 任务列表、新建、搜索 | GET/POST/DELETE /api/tasks |
| `TaskStream` | 对话、阶段卡片、大纲树 | messages + SSE + outline |
| `SlidePanel` | 逐页卡片列表 | GET /api/tasks/{id}/slides |
| `SlideCard` | 单页预览/代码 Tab | slide.html_code |
| `SettingsDrawer` | API 配置 | settings API |
| `AgentOrchestrator` | 状态机调度 | 内部调用 LLM/Image/Search 适配器 |

**拟新增后端模块：** `backend/app/agent/`（planner.py、executor.py、verifier.py、state_machine.py）、`backend/app/adapters/`（llm、image、search）。

### 10.6 技术选型与风险

| 选型 | 说明 | 风险与缓解 |
|------|------|-----------|
| PyCore + FastAPI | 统一后端脚手架 | 严格复用 pycore，不重写 server |
| SQLite | 本地单用户 | 后续多用户需迁移 PostgreSQL |
| SSE | Agent 进度推送 | 断线重连 + 轮询 fallback |
| 博查 API | 中文检索 | Key 缺失时跳过检索 |
| 豆包/百炼配图 | 图片生成 | 失败时用占位图 |
| httpx trust_env=False | 外部 HTTP | 避免代理污染 |

### 10.7 关联文档

| 文档 | 路径 |
|------|------|
| 接口契约 | `docs/api-contracts.md` |
| 开发计划 | `docs/Plan.md` |
| HTML 原型 | `docs/prototypes/` |
