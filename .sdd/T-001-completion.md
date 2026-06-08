# T-001 完成报告：工作台三栏布局 + 侧栏任务列表 Mock

完成时间：2026-06-07

---

## 修改 / 新增的文件

### 配置文件
- `frontend/package.json` — 依赖声明（React 18 + Vite 6 + antd 5 + zustand 5 + react-router-dom 6 + axios）
- `frontend/tsconfig.json` — TypeScript 编译配置
- `frontend/tsconfig.node.json` — Vite 配置文件的 TS 编译配置（composite: true）
- `frontend/vite.config.ts` — Vite 配置：/api 代理 http://localhost:8099，/ws 代理，端口 5199
- `frontend/.env` — VITE_API_BASE_URL=/api, VITE_USE_MOCK=true, VITE_BACKEND_PROXY_TARGET=http://localhost:8099
- `frontend/eslint.config.js` — ESLint 9 flat config（@typescript-eslint + react-hooks + react-refresh）
- `frontend/index.html` — 应用入口 HTML

### 类型定义
- `frontend/src/types/task.ts` — 完整类型定义（TaskStatus/SceneType/TaskListItem/TaskCreateData/TaskDetailData/TaskDeleteData/ApiResponse/PaginatedData/UiStep + UI_STEP_LABELS 映射）
- `frontend/src/types/index.ts` — 统一导出

### Mock 层
- `frontend/src/mocks/tasks.ts` — GET /api/tasks / POST /api/tasks / DELETE /api/tasks/{id} Mock（字段严格对齐 api-contracts.md，内部实体与响应 DTO 分离）
- `frontend/src/mocks/index.ts` — 统一导出

### 服务层
- `frontend/src/services/api.ts` — axios 单例（baseURL 从 VITE_API_BASE_URL 读取，含请求/响应拦截器）
- `frontend/src/services/taskService.ts` — getTasks / createTask / deleteTask（VITE_USE_MOCK=true 走 Mock，false 走真实 API）

### 状态管理
- `frontend/src/stores/useTaskStore.ts` — Zustand store（tasks / activeTaskId / fetchTasks / addTask / removeTask / setActiveTask）

### 样式
- `frontend/src/styles/index.css` — 全局样式 + 设计 token（与 docs/prototypes/assets/common.css 完全对齐）

### 组件
- `frontend/src/components/TopBar.tsx` — 顶栏：任务标题 + 6 步宏观进度条（步骤状态 done/active，颜色 #7c3aed）
- `frontend/src/components/TopBar.module.css`
- `frontend/src/components/Sidebar.tsx` — 侧栏：新建任务按钮、搜索过滤、历史任务卡片（场景标签 + 状态徽章）、悬浮删除按钮 + 二次确认 Modal、底部本地用户
- `frontend/src/components/Sidebar.module.css`

### 页面
- `frontend/src/pages/WorkspacePage.tsx` — 工作台页面：三栏 Grid 布局、中栏空态 Task Stream、右栏空态幻灯片占位
- `frontend/src/pages/WorkspacePage.module.css`

### 路由
- `frontend/src/router/index.tsx` — 路由配置（/ 和 /workspace/:taskId 均渲染 WorkspacePage）

### 入口
- `frontend/src/main.tsx` — React 应用入口（antd ConfigProvider + locale zh_CN + colorPrimary #7c3aed）
- `frontend/src/vite-env.d.ts` — Vite 环境变量类型声明

---

## 验证命令结果

| 命令 | 结果 |
|------|------|
| `npm run type-check` | ✅ 通过（0 错误） |
| `npm run lint` | ✅ 通过（0 错误，0 警告） |
| `npm run build` | ✅ 通过（dist/ 构建成功，500KB JS + 16KB CSS） |

---

## Dev 启动方式

**Agent / Tester 自动验证（端口 5199）：**
```bash
cd frontend && npm run dev -- --host 127.0.0.1 --port 5199
```

**用户门禁验收（端口 5175）：**
```bash
cd frontend && VITE_BACKEND_PROXY_TARGET=http://localhost:8003 npm run dev -- --host 127.0.0.1 --port 5175
```

---

## 设计对齐说明

- 三栏 Grid：`var(--sidebar-width) minmax(300px, 1fr) minmax(560px, 1.4fr)` — 与 prototype common.css 完全一致
- 主色 `#7c3aed`，背景 `#f9fafb`（侧栏）/ `#ffffff`（中/右栏），边框 `#e5e7eb` — 与原型 100% 对齐
- 顶栏 56px，步骤圆圈 28px — 与原型 100% 对齐
- 文案：「新建任务」「搜索会话」「Task Stream」「等待输入…」「等待生成…」「本地用户」均与 workspace-empty.html 一致

---

## Mock 字段对齐确认

GET /api/tasks 响应 `TaskListItem` 字段：id / title / scene_type / status / ui_step / page_count / slide_count / created_at / updated_at — 均为 api-contracts.md 已定义字段的子集，无额外字段。

---

敏感配置说明：无 API Key 写入代码或报告，`.env` 仅含代理目标 URL。
