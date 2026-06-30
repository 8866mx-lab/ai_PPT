# ai_PPT 产品需求文档（PRD）

> 2026-06-27 修订 · C→P→E→V Agent 架构 + LangGraph 编排 + Agent Timeline 展现

---

## 1. 背景与调研结论

### 1.1 项目目标

让用户用自然语言描述需求，由 AI Agent 自动生成结构清晰、视觉专业的 HTML 幻灯片，将「从想法到可演示」的时间从数小时压缩到数分钟。

### 1.2 目标用户

职场人士、学生、自媒体、企业团队；B 端 + C 端均覆盖。优先场景：**工作汇报**、**课程讲义**。

### 1.3 竞品参考方向

- **澄清交互主参考**：Anygen — 可折叠思考过程、思考后引导回复、内嵌澄清卡片、智能默认 + 延时自动提交
- **流程主参考**：Genspark AI Slides — 对话驱动、联网调研、大纲确认、对话精修
- **辅助**：天工（HTML 生成路径）、Kimi（场景化入口、大纲编辑）
- **差异化**：每页 HTML 代码 + 渲染双视图；MVP 不做 PPTX 导出
- **架构演进**：Planner-Executor-Verifier 为后续方向（详见 `docs/ARCHITECTURE.md`）

### 1.4 技术栈

| 层 | 选型 |
|----|------|
| 前端 | React + TypeScript + Vite + Ant Design |
| 后端 | Python 3.11+ / FastAPI / PyCore |
| 存储 | SQLite（本地单用户） |
| Agent 架构 | **Coordinator → Planner → Executor → Verifier**；编排 **LangGraph**（见 `docs/ARCHITECTURE.md`） |

---

## 2. 页面清单与跳转逻辑

### 2.1 页面清单

| 序号 | 页面名称 | 页面类型 | 可见角色 | 入口来源 | 跳转去向 |
|------|---------|---------|---------|---------|---------|
| P01 | 任务列表页 | 列表页 | 本地用户 | 直接访问 / 顶栏「首页」 | P02 |
| P02 | PPT 生成工作区 | 对话+工作区复合页 | 本地用户 | P01 新建 / 点击任务 | P01 |
| P03 | 系统设置页 | 表单页 | 本地用户 | 顶栏「设置」 | P01 / 上一页 |

### 2.2 P02 内容区（非 Tab，随阶段自然出现）

| 区域 | 说明 | 出现时机 |
|------|------|---------|
| 中栏对话流 | 用户气泡、思考块、引导回复、澄清卡、阶段卡片 | 全程 |
| 中栏大纲树 | 可拖拽/增删/改标题 +「确认大纲」 | `OUTLINE_GENERATED` 起 |
| 右栏预览 | 大纲预览 / 主题样页 / 逐页幻灯片卡片（16:9） | 有产物后出现 |

> **不做**顶栏 6 步进度条、不做「任务进度 / 大纲 / 预览」Tab 切换。流程感来自中栏消息流纵向滚动；新阶段卡片在下方追加，历史上屏内容保留（可折叠项见 §3.2.1）。

### 2.3 页面跳转图

```text
直接访问 → P01 任务列表页
              ├─ [+ 新建任务] ──→ P02（新任务）
              ├─ 点击任务卡片 ──→ P02（继续）
              └─ 顶栏「设置」──→ P03

P02：顶栏仅展示当前任务标题；左栏切任务；中栏对话流；右栏按阶段展示产物
```

### 2.4 全局布局

采用**单页三栏工作台**（详见 `docs/prototypes/README.md`）：

| 区域 | 职责 | PRD 映射 |
|------|------|---------|
| 左侧栏 240px | + New Chat、搜索会话、历史列表、用户入口 | P01 能力内嵌 |
| 顶栏 | **仅当前任务标题**（无宏观进度条） | P02 上下文标题 |
| 中栏 Task Stream | **Agent Timeline**：叙述、计划卡、搜索/阅读/演示/校验事件、澄清卡、大纲/主题确认 | P02 主交互区 |
| 右栏（≥1.4fr） | **仅**有真实 `html_code` 的幻灯片预览+代码 Tab | P02 产物预览 |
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
| F-02-03 | Coordinator 任务理解 | 意图/槽位/上下文 | 思考块 + `agent.narration` |
| F-02-04 | Coordinator 需求澄清 | Anygen 式澄清卡 | 见 §3.2.1 |
| F-02-05 | Planner 任务规划 | 由模型拆解 N 步可执行计划（N≥1） | `AgentPlanCard` 展示全部步骤 |
| F-02-06 | Executor 素材收集 | 检索 + 文件解析 | 搜索/阅读 pill（真实发生时） |
| F-02-07 | Executor 证据归纳 | 整理关键信息 | 阶段摘要 pill |
| F-02-08 | Executor 大纲生成 | 生成页面结构 | 中栏大纲树；**右栏不展示大纲** |
| F-02-09 | 大纲确认 | 用户确认后开始生成 | 中栏大纲确认卡 |
| F-02-10 | Executor 逐页拆解 | 按页内容方案 | Timeline 演示操作 pill + 计划步状态 |
| F-02-11 | Executor 配图/HTML | 配图与 HTML 生成 | 计划步 running；有 html 后右栏预览 |
| F-02-12 | HTML 代码生成 | 生成幻灯片 HTML | `html_code` 非空后右栏展示 |
| F-02-13 | Verifier 校验 | brief/outline/theme/HTML | 校验摘要 + 修复计划卡 |
| F-02-14 | 幻灯片预览 | 逐页预览 + 代码 | 右栏仅真实 HTML slides |
| F-02-15 | 对话式局部修改 | 按指令修改指定页 | 说「改第 3 页」后该页重跑 |
| ~~F-02-16~~ | ~~工作区 Tab 切换~~ | **已废弃** | 由三栏 + 对话流纵向滚动替代 |

#### 3.2.1 需求澄清交互规格（Anygen 对齐）

用户发送首条需求后，中栏按**固定顺序**展示四段内容（均在对话流内，非弹窗）：

```text
用户气泡
  → ① 可折叠「思考过程」块（LLM 流式）
  → ② 助手引导回复（LLM）
  → ③ 澄清卡片「收集 PPT 制作需求」（仅含缺口字段）
  → ④ 15s 倒计时后自动提交（或用户点「全部跳过」）
```

**① 思考过程（LLM 必调）**

| 项 | 规格 |
|----|------|
| 生成 | 单次 LLM 调用产出 `traceEvents`（3–6 条）+ `introMessage` + `questions` |
| 展示 | SSE 逐条推送；顶栏显示「已完成 {elapsed}s」；默认可展开 |
| 收起 | 澄清卡片字段就绪后自动折叠；用户可手动展开/收起 |
| 语言 | 中文叙事，面向用户可读 |
| 禁止 | 内部字段名、评分、JSON、CoT 符号、英文技术术语堆砌 |

**叙事范式（反推 Anygen）** — 每条 `traceEvent` 按此逻辑递进，不必逐步照搬标题：

1. **梳理演示策略**：这是什么类型的演示、核心目标与叙事重心
2. **明确信息缺口**：用户已说了什么、还缺什么、为何影响成稿
3. **设计收集方式**：为何用表单而非继续追问、打算确认哪些维度
4. **细化字段与默认**：各字段如何预填、为何推荐某受众/篇幅/风格
5. **准备展示表单**：收尾，说明即将请用户补充（最后一条 `status: active`）

**② 引导回复（`introMessage`）**

思考流结束后，在中栏展示一条 assistant 气泡，例如邀请用户填写下方表单或上传参考资料。由 LLM 生成，语气温和、2–3 句。

**③ 澄清卡片**

| 项 | 规格 |
|----|------|
| 标题 | 「收集 PPT 制作需求」；左侧 ✎ 图标；右侧可折叠 |
| 字段范围 | **由 LLM 根据 TaskBrief + 用户原话判断**：只展示用户**尚未明确告知**的维度 |
| 候选维度 | 主题/核心内容、目标受众、预期篇幅、视觉风格与配色、用途、资料来源、语言等 |
| 控件类型 | 长文本 → 多行输入；枚举 → Pill 单选（带说明 + 智能默认）；视觉风格 → **主题预览卡**（见下） |
| 已获知信息 | 不展示对应区块；写入 brief 默认值，不在卡中重复追问 |

**主题预览卡（视觉风格字段专用）**

当 LLM 判定需要确认 `visualStyle` 时，该字段使用 Anygen 式预览卡，而非纯文字 Pill：

- 每张卡：迷你幻灯片缩略图（标题区 + 正文区配色）+ 左下角 2 个色点（主色/辅色）+ 风格名称（如「现代商务蓝」）
- 用户点选整张卡即选中；默认选中 LLM 推荐项
- 若本轮 `questions` 不含视觉风格，则不展示预览卡区块

**④ 提交策略**

| 行为 | 规格 |
|------|------|
| 自动提交 | 澄清卡片展示后启动 **15s** 倒计时；到时提交用户已选/已填答案 |
| 默认兜底 | 用户未改动任何项 → 提交 LLM 推荐的默认值 |
| 全部跳过 | 卡片底部按钮文案 **「全部跳过」**；立即以当前值（含默认）提交并进入后续流程 |
| 提交反馈 | 底部状态：「已自动提交」/「正在保存…」 |

**澄清期布局**：右栏隐藏；无 `html_code` 时始终隐藏右栏（见 §3.2.4）。

**角色归属**：§3.2.1 全部归属 **Coordinator**；澄清完成后进入 **Planner**。

#### 3.2.2 Agent Timeline（中栏任务展现）

澄清完成后及全链路执行过程，中栏以 **Agent Timeline** 展现（Genspark 式），由 `agentTimelineAdapter` 统一驱动。

**展现类型（按时间追加，不删除历史）**：

| 类型 | 组件 | 触发 |
|------|------|------|
| 自然语言说明 | `AgentNarration` | 各角色 emit `agent.narration` |
| 任务计划卡 | `AgentPlanCard` | Planner emit `agent.plan`；步骤状态 `agent.plan.step` |
| 搜索 pill | `AgentEventPill` | 真实搜索 `agent.search` |
| 阅读 pill | `AgentSourceList` | 真实 URL `agent.read` |
| 阶段摘要 | `AgentEventPill` | `agent.summary`（非 CoT） |
| 演示操作 | `AgentPresentationAction` | `agent.presentation` |
| 校验/修复 | `AgentVerifyIssue` + PlanCard | `agent.verify.issue` + 新 plan |

**计划卡状态**：`pending` ○ · `running` ◉ · `completed` ✓ 置灰 · `failed` 失败标。

**Planner 规则**：步数 **由模型根据任务复杂度拆解**（可为 1 步或多步）；产出的每一步都必须在 PlanCard 展示，执行中同步更新步骤状态。

**滚动规则**：新事件在下方追加；可折叠项（Coordinator 思考块）单独标明；其余正常展示。

**废弃 UI**：旧阶段卡片墙、BriefSummary 长表、右侧大纲/主题/需求摘要、工具参数、Debug Drawer。

**保留**：用户气泡、澄清卡、大纲/主题确认卡、失败重试卡。

#### 3.2.3 右侧预览门禁

```text
showPreviewPanel = ∃ slide ∈ slides : slide.html_code.trim().length > 0
```

| 条件 | 行为 |
|------|------|
| 无真实 html_code | 右栏不出现；中栏居中；不展示空预览/大纲/摘要 |
| 有真实 html_code | 右栏 `SlidePanel` 仅展示 HTML 幻灯片 |

大纲确认卡、主题确认卡：**仅中栏**；右栏 never 展示大纲树或主题字段表。

#### 3.2.4 LLM 提示词草案（Coordinator 澄清单次调用）

实现落点：`backend/src/services/pipeline/prompts/clarification.py`（与代码同步维护）。

```text
【System】
你是 PPT 需求澄清顾问。根据用户首条消息、TaskBrief、评分结果 askFields，一次输出：

1) traceEvents：3–6 条用户可见思考过程（非思维链）
2) introMessage：思考结束后的引导回复（2–3 句中文）
3) questions：仅针对 askFields 中的缺口字段（用户未明确说明的维度）

【traceEvents 写作 — 反推 Anygen】
- 用自然叙事说明「我正在想什么、为什么、下一步做什么」
- 递进：演示策略 → 信息缺口 → 收集方式 → 字段与默认值 → 准备表单
- title：4–14 字；detail：2–4 句，可引用用户原话
- 最后一条若仍需用户填表：status=active；之前均为 done

【questions】
- 只问 askFields 列出的字段；用户消息中已明确的信息不得重复提问
- 每题含：field、groupTitle、question、type、optionCards（或 textarea）、reason、defaultValue
- visualStyle 题型使用 theme_preview_card（3–4 个带 previewColors 的选项）
- 为未问字段生成推荐默认值写入 brief

【introMessage】
- 友好邀请用户补充下方表单，或上传现有文档/大纲

【输出】纯 JSON：{ traceEvents, introMessage, questions, briefDefaults }
```

#### 3.2.5 Timeline 验收场景

| 场景 | 中栏 | 右栏 |
|------|------|------|
| **A** 刚提交需求 | 用户消息 + Narration + Coordinator 思考 +（可选）澄清卡 | 不出现 |
| **B** 澄清完成→规划 | PlanCard（模型拆解的 N 步），一项 running | 不出现 |
| **C** 检索 | Narration + 搜索/阅读 pill + 摘要 pill | 不出现 |
| **D** 大纲 | 完成说明 + PresentationAction + 大纲确认卡 | 不出现 |
| **E** 生成中无 html | 制作幻灯片 PlanCard + 页状态 | 不出现 |
| **F** 有 html_code | Timeline 继续 | HTML 幻灯片预览 |
| **G** Verifier 异常 | VerifyIssue + 修复 PlanCard | 仅有 html 时出现 |

#### 功能边界

| 功能编号 | 包含 | 不包含 |
|---------|------|--------|
| F-02-01 | 文字输入、对话历史 | 语音输入 |
| F-02-02 | PDF/Word/TXT/图片，单任务 ≤5 文件 | 视频、Excel、PPT 解析 |
| F-02-03 | Coordinator 思考块 + narration | 自定义场景模板 |
| F-02-04 | Coordinator 澄清全流程 | 固定 4 字段全展示 |
| F-02-05 | AgentPlanCard；模型拆解的 N 步全展示 | 展示 LLM 内部 CoT |
| F-02-06 | 真实搜索/阅读 Timeline 事件 | URL 爬取 |
| F-02-07 | agent.summary 阶段摘要 | 深度数据分析 |
| F-02-08 | 中栏大纲树 + 中栏确认卡 | 右栏大纲；富文本正文 |
| F-02-09 | 大纲确认门禁 | 确认后重新编辑大纲（V2） |
| F-02-10 | 逐页内容方案与布局意图 | 直接生成 HTML |
| F-02-11 | 豆包/百炼配图；简单图表 | 复杂动画、交互图表 |
| F-02-12 | 16:9 HTML 幻灯片片段 | PPTX/PDF |
| F-02-13 | 页数、非空、图片可加载检查 | 美学评分 |
| F-02-14 | 逐页卡片、预览/代码 Tab | 全屏放映、HTML 下载 |
| F-02-15 | 按页码局部重生成 | 可视化拖拽编辑 |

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
| BR-01 | 运行时 C→P→E→V：Coordinator（含澄清）→ Planner → Executor → Verifier |
| BR-02 | Planner 由模型拆解 N 步计划（N≥1），每一步均展示；Executor 按步执行并更新计划状态 |
| BR-03 | 大纲确认前：检索/归纳/大纲由 Executor 执行；大纲确认是用户门禁 |
| BR-04 | 大纲确认后：逐页→配图→HTML→Verifier；失败由 Verifier 触发修复子计划 |
| BR-05 | 配图/图表/素材在 HTML 生成之前完成 |
| BR-06 | 大纲确认、主题确认为用户门禁；澄清可 15s 自动提交或「全部跳过」 |
| BR-07 | 各角色进入下一阶段前 emit `agent.narration` |
| BR-08 | 右栏仅 `html_code` 非空时展示 |
| BR-09 | 默认页数上限 10 页 |
| BR-10 | 局部重生成重跑 Executor+Verifier（仅目标页） |
| BR-11 | API Key 仅存本地 `.env` |
| BR-12 | 任务数据本地 SQLite + LangGraph checkpoint 持久化 |

### 4.4 V1 / MVP

| 页面 | 包含 | 排除 | 理由 |
|------|------|------|------|
| P01 | F-01-01~04 | 搜索/筛选/批量删除 | 单用户任务量有限 |
| P02 | F-02-01~15 核心链路 | 语音、URL 爬取、Excel/PPT 解析、全屏、下载、顶栏进度条、Tab 切换 | 聚焦主流程跑通 |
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

### 5.1 Agent 主链路（C→P→E→V + LangGraph）

- **触发**：用户在 P02 发送首条消息或上传文件
- **编排**：**LangGraph** 图节点实现四角色；共享 `TaskState` + checkpoint（详见 `docs/ARCHITECTURE.md`）
- **迁移**：现有 `orchestrator.py` / WorkflowNode 能力逐步迁入 graph 节点内复用
- **推送**：SSE `task.snapshot` + `workflow` 事件（含 `agent.narration`、`agent.plan` 等）
- **门禁**：澄清 / 大纲 / 主题 → graph `interrupt` + `confirmation.required`

### 5.2 Coordinator（理解 + Anygen 澄清）

- **输出**：`normalized_query`、`intent`、`slots`、`missing_slots`、`context_pack`、`need_clarification`、`clarification_questions`
- **澄清 UX**：§3.2.1；`traceEvents` + `introMessage` + 缺口表单
- **`agent.narration`**：理解完成后 emit
- **提示词**：§3.2.4；`prompts/clarification.py`

### 5.3 Planner（任务规划）

- **输入**：Coordinator 输出包
- **输出**：`TaskPlan`（模型拆解 N 步，N≥1；每步 tool + expected_artifact）+ `agent.plan` + `agent.narration`
- **前端**：`AgentPlanCard`；步骤状态随 Executor 更新

### 5.4 Executor（执行）

- **职责**：按 Plan 逐步执行检索、阅读、大纲、主题、配图、HTML
- **事件**：`agent.search`、`agent.read`、`agent.summary`、`agent.presentation`、`agent.plan.step`
- **产物**：artifact、`slides.html_code`

### 5.5 素材收集（Executor 子能力）

- **联网检索**：调用博查 API，`httpx.AsyncClient(trust_env=False)`，返回摘要 + 来源 URL
- **文件解析**：
  - PDF：`pypdf` 或 `pdfplumber`
  - Word：`python-docx`
  - TXT：直接读取
  - 图片：OCR 可选（V2），MVP 仅作配图参考元数据
- **存储**：解析结果写入 `task.evidence_sources[]`

### 5.6 证据归纳（Executor 子能力）

- **实现**：LLM 读取检索摘要 + 文件解析结果，输出 `EvidenceSummary`
- **前端**：`agent.summary` pill

### 5.7 大纲生成（Executor 子能力）

- **实现**：LLM 输出 `Outline`
- **前端**：中栏大纲树 + 中栏大纲确认卡（右栏不展示）

### 5.8 Verifier（校验 + 修复）

- **校验**：brief / outline / theme / HTML；页空、损坏、缺页
- **失败**：`agent.verify.issue` + Planner 生成修复子计划 + 新 `AgentPlanCard`
- **前端**：Timeline 场景 G（见 §3.2.5）

### 5.9 Slide Planner 逐页拆解（确认后）

- **实现**：逐页调用 LLM，输入大纲页 + 证据，输出 `SlidePlan`（layout_type, content_blocks[], visual_hints[]）
- **顺序**：按页 index 串行或有限并行（≤3 并发）

### 5.10 配图 / 图表 / 素材匹配

- **配图**：根据 `visual_hints` 调用豆包/百炼 Image API，返回图片 URL 或 base64，存本地 `uploads/`
- **图表**：数据类页面用 LLM 生成 Chart.js / ECharts 配置 JSON
- **素材匹配**：优先用户上传图片，其次生成配图，最后检索缩略图（V2）
- **输出**：`SlideAssets`（images[], chart_config?, matched_files[]）

### 5.11 HTML 代码生成

- **实现**：LLM 输入 `SlidePlan` + `SlideAssets`，输出单页 HTML 片段（内联 CSS，16:9 容器）
- **约束**：system prompt 限定幻灯片 DOM 结构，便于 Verifier 解析

### 5.12 对话式局部修改

- **实现**：LLM 解析用户意图 → 定位 `target_page_index` → 重跑 5.7→5.10（仅该页）
- **上下文**：携带该页当前 HTML + 用户修改指令

### 5.13 本地持久化

- **SQLite 表**：tasks, messages, outline_pages, slides, evidence_sources, uploaded_files, settings
- **文件**：`uploads/{task_id}/` 存上传文件与生成图片

---

## 6. AI 功能配置

### 6.1 AI 参与功能

| 阶段 | AI 角色 |
|------|---------|
| Coordinator | 意图/槽位/澄清/思考块/narration |
| Planner | 模型拆解 N 步计划 + narration |
| Executor | 检索/大纲/HTML + Timeline 事件 |
| Verifier | 校验 + 修复子计划 |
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
| 必须用户确认 | 大纲确认；澄清可 15s 自动提交或「全部跳过」 |
| 必须追问 | 仅 LLM 判定为缺口且 askFields 命中的维度 |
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
| 澄清交互修订（Anygen） | ✅ PRD §3.2.1 | 2026-06-27 |
| C→P→E→V + LangGraph + Timeline | ✅ PRD §3.2.2~3.2.3 + ARCHITECTURE.md | 2026-06-27 |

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
│  ├─ Agent 编排：orchestrator.py + WorkflowNode 固定管线       │
│  │   （PEV 三角色为演进方向，见 docs/ARCHITECTURE.md）          │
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
| `AgentTimeline` | narration/plan/search/read/presentation/verify | workflowEvents + adapter |
| `TaskStream` | 用户气泡 + Timeline + 澄清/确认卡 + 输入 | messages + SSE |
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
