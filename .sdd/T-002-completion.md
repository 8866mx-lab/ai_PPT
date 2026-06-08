# T-002 完成报告：Task Stream 对话流 + 大纲编辑 Mock

完成时间：2026-06-07

---

## 修改 / 新增的文件

### 类型定义
- `frontend/src/types/message.ts` — Message / MessagesData / SendMessageData
- `frontend/src/types/file.ts` — UploadedFileData
- `frontend/src/types/planStep.ts` — PlanStep / PlanStepsData
- `frontend/src/types/evidence.ts` — EvidenceData / EvidenceSummaryPoint / EvidenceSource
- `frontend/src/types/outline.ts` — OutlinePage / OutlineData / OutlineUpdateData / OutlineConfirmData
- `frontend/src/types/sse.ts` — SSE 事件类型定义
- `frontend/src/types/index.ts` — 统一导出扩展

### Mock 层
- `frontend/src/mocks/data.ts` — 演示数据（大纲/计划步骤/证据/幻灯片 HTML）
- `frontend/src/mocks/store.ts` — 任务运行时内存存储
- `frontend/src/mocks/messages.ts` — GET/POST messages Mock
- `frontend/src/mocks/files.ts` — POST files Mock（类型校验 + 5 文件上限）
- `frontend/src/mocks/planSteps.ts` — GET plan-steps Mock
- `frontend/src/mocks/evidence.ts` — GET evidence Mock
- `frontend/src/mocks/outline.ts` — GET/PUT outline + POST confirm Mock
- `frontend/src/mocks/stream.ts` — Mock SSE 状态机（理解→澄清→规划→素材→归纳→大纲→确认）
- `frontend/src/mocks/tasks.ts` — 扩展 GET task 详情 + 运行时初始化
- `frontend/src/mocks/index.ts` — 统一导出

### 服务层
- `frontend/src/services/messageService.ts`
- `frontend/src/services/fileService.ts`
- `frontend/src/services/planStepService.ts`
- `frontend/src/services/evidenceService.ts`
- `frontend/src/services/outlineService.ts`
- `frontend/src/services/streamService.ts`
- `frontend/src/services/taskService.ts` — 新增 getTask

### 状态管理
- `frontend/src/stores/useWorkspaceStore.ts` — 工作区数据加载 + SSE 事件处理
- `frontend/src/stores/useTaskStore.ts` — 新增 updateTaskInList

### 组件
- `frontend/src/components/TaskStream.tsx` — 对话气泡、阶段卡片、计划步骤、证据归纳、大纲 Tree 拖拽、确认大纲按钮、输入区附件
- `frontend/src/components/TaskStream.module.css`

### 页面
- `frontend/src/pages/WorkspacePage.tsx` — 集成 TaskStream + SSE 连接
- `frontend/src/pages/WorkspacePage.module.css` — 精简（右栏样式移至 SlidePanel）
- `frontend/src/components/Sidebar.tsx` — 生成中状态文案、设置入口

---

## 验收对照

| 验收项 | 状态 |
|--------|------|
| 输入发送后出现用户/AI 气泡 | ✅ |
| 文件上传图标 + 标签展示 | ✅ |
| 阶段卡片（理解/规划/证据/大纲） | ✅ |
| 计划步骤卡片 pending/running/done | ✅ |
| 证据归纳卡片 + 来源标注 | ✅ |
| 大纲 Tree 拖拽排序 + 增删页 | ✅ |
| 确认大纲按钮仅 awaiting_outline_confirm 可见 | ✅ |
| 步骤条随 Mock status 切换（④大纲/⑤生成） | ✅ |
| VITE_USE_MOCK=true 无真实网络请求 | ✅ |

---

## 质量门禁

- `npm run type-check` ✅
- `npm run lint` ✅
- `npm run build` ✅

---

## 演示路径

1. 新建任务 → 输入「帮我做一份 AI Agent 发展史的课件，8 页」→ 发送
2. Mock SSE 驱动阶段卡片依次出现 → 大纲卡片出现
3. 点击「确认大纲，开始生成」→ 步骤条切到 ⑤

或直接打开 `mock-task-003`（待确认大纲态）查看大纲编辑 UI。
