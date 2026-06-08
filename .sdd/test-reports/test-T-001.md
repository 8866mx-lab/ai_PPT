# 测试报告：T-001 工作台三栏布局 + 侧栏任务列表 Mock

**测试时间**：2026-06-07 15:30
**Tester Agent ID**：tester-subagent（Cursor）

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | 打开 http://localhost:5175 看到三栏工作台：左侧栏 240px 含「+ New Chat」按钮和历史任务列表，中栏显示空态等待输入提示，右栏显示「等待生成」占位 | PASS | `--sidebar-width: 240px`；侧栏「新建任务」按钮（与原型一致）；中栏「等待输入…」；右栏「等待生成…」。AC 中「+ New Chat」为英文表述，原型与实现均为「新建任务」，以原型为准 PASS |
| 2 | 侧栏点击「+ New Chat」后列表新增一条「未命名任务」卡片，工作区切换到该任务空白对话状态 | PASS | `mockCreateTask` 默认 title = '未命名任务'；`addTask()` 后 `navigate('/workspace/${newTask.id}')` 跳转 |
| 3 | 侧栏显示历史任务卡片，卡片包含任务标题、场景类型标签和状态徽章 | PASS | Sidebar 渲染 `task.title`、`SCENE_TYPE_LABELS[task.scene_type]`、`STATUS_LABELS[task.status]`，三项均已实现 |
| 4 | 侧栏搜索框输入关键字后，任务列表实时过滤，只显示标题匹配的任务 | PASS | `onSearchChange` → `fetchTasks(keyword)`；`mockGetTasks` 按 `title.toLowerCase().includes(kw)` 过滤 |
| 5 | 侧栏任务卡片悬浮出现删除按钮，点击后弹出二次确认对话框，确认后卡片从列表消失 | PASS | `hoverTaskId` 状态控制悬浮显示；Ant Design `Modal` 弹窗二次确认；`onDeleteTask` 触发 `removeTask` |
| 6 | 顶栏步骤条显示 6 个步骤，空态下步骤 ① 高亮，步骤标签与 api-contracts.md 的 UI 步骤映射一致 | PASS | `STEPS = [1,2,3,4,5,6]`；空态时 `activeTask=null` → `activeStep=1`；`UI_STEP_LABELS` 与 api-contracts.md 映射（1→理解/2→规划/3→素材/4→大纲/5→生成/6→完成）一致 |
| 7 | 页面布局与 docs/prototypes/workspace-empty.html 视觉一致（三栏比例、配色、字体、圆角） | PASS | 三栏 Grid：`var(--sidebar-width) minmax(300px,1fr) minmax(560px,1.4fr)`；主色 `#7c3aed`；背景 `#ffffff`/`#f9fafb`；边框 `#e5e7eb`；圆角 `--radius-sm:8px` / `--radius-md:12px`；与原型 common.css 完全对齐 |
| 8 | 窗口宽度缩放到 1280px 时布局不破裂，主内容区仍可正常使用 | PASS | `body { min-width: 1280px }`；中栏 `minmax(300px,1fr)` 不被压缩；右栏 `minmax(560px,1.4fr)` 保证最小宽度 |

## 技术检查逐条验证

| # | 检查项 | 结果 | 说明 |
|---|--------|------|------|
| 1 | npm run type-check 通过 | PASS | 执行 `npm run type-check` → 退出码 0，0 错误 |
| 2 | npm run lint 通过 | PASS | 执行 `npm run lint` → 退出码 0，0 错误，0 警告 |
| 3 | npm run build 通过 | PASS | 执行 `npm run build` → 退出码 0，dist/ 构建成功（500KB JS + 16KB CSS），chunk size 警告不影响构建结果 |
| 4 | vite.config.ts 已配置 /api proxy 到 8099，VITE_API_BASE_URL=/api | PASS | `vite.config.ts` proxy `/api` → `VITE_BACKEND_PROXY_TARGET`（默认 `http://localhost:8099`）；`.env` 中 `VITE_API_BASE_URL=/api`；注：TC 写 `127.0.0.1:8099`，实现用 `localhost:8099`（功能等价，与 harness 协议一致） |
| 5 | VITE_USE_MOCK=true 时 Mock 层返回数据结构符合 api-contracts.md | PASS | `TaskListItem` 字段：id/title/scene_type/status/ui_step/page_count/slide_count/created_at/updated_at — 均为 api-contracts.md GET /api/tasks 已定义字段的子集，无额外字段溢出 |
| 6 | 路由 / 正确渲染工作台，/workspace/:taskId 可访问对应任务 | PASS | `router/index.tsx` 路由表：`/` 和 `/workspace/:taskId` 均渲染 `WorkspacePage` |

## 代码质量检查

| 项目 | 结果 | 说明 |
|------|------|------|
| 硬编码密钥 | 无 | `.env` 仅含代理 URL，无 API Key 写入代码 |
| TODO/FIXME | 无 | 代码中无待办标记 |
| 导入路径 | 正确 | `@/` alias 正确配置，所有导入可解析 |
| httpx 安全 | 不适用 | 纯前端任务，无 httpx 使用 |

## 原型文案对齐确认

| 文案 | 原型 | 实现 | 对齐 |
|------|------|------|------|
| 新建按钮 | 新建任务 | 新建任务 | ✓ |
| 搜索框 placeholder | 搜索会话 | 搜索会话 | ✓ |
| 中栏标题 | Task Stream | Task Stream | ✓ |
| 中栏空态 | 等待输入… | 等待输入… | ✓ |
| 右栏空态 | 等待生成… | 等待生成… | ✓ |
| 底部用户 | 本地用户 | 本地用户 | ✓ |
| 底部头像 | 用 | 用 | ✓ |
