# T-003 完成报告：幻灯片卡片列表 + 设置抽屉 + Mock 层总线完整配线

完成时间：2026-06-07

---

## 修改 / 新增的文件

### 类型定义
- `frontend/src/types/slide.ts` — SlideListItem / SlidesData / SlideDetailData / SlideRegenerateData
- `frontend/src/types/settings.ts` — SettingsData / SettingsUpdateBody / SettingsTestData

### Mock 层（api-contracts.md 全量覆盖）
- `frontend/src/mocks/slides.ts` — GET slides / GET slide / POST regenerate
- `frontend/src/mocks/settings.ts` — GET/PUT settings / POST settings/test
- `frontend/src/mocks/stream.ts` — slide_progress / slide_ready 事件驱动逐页生成
- `frontend/src/mocks/index.ts` — 导出全部 Mock handler

### 服务层
- `frontend/src/services/slideService.ts`
- `frontend/src/services/settingsService.ts`

### 组件
- `frontend/src/components/SlidePanel.tsx` — 右栏幻灯片列表 + 空态/生成态
- `frontend/src/components/SlidePanel.module.css`
- `frontend/src/components/SlideCard.tsx` — 预览/代码 Tab、16:9 iframe、语法高亮、复制按钮
- `frontend/src/components/SlideCard.module.css`
- `frontend/src/components/SettingsDrawer.tsx` — Ant Design Drawer 480px，LLM/配图/检索配置

### 依赖
- `frontend/package.json` — 新增 react-syntax-highlighter + @types/react-syntax-highlighter

### 页面
- `frontend/src/pages/WorkspacePage.tsx` — 集成 SlidePanel + SettingsDrawer + 全流程 SSE

---

## Mock 接口清单（全部已实现）

| 接口 | Mock 文件 |
|------|-----------|
| GET/POST/DELETE /api/tasks | tasks.ts |
| GET /api/tasks/{id} | tasks.ts |
| GET/POST /api/tasks/{id}/messages | messages.ts |
| POST /api/tasks/{id}/files | files.ts |
| GET /api/tasks/{id}/stream | stream.ts |
| GET /api/tasks/{id}/plan-steps | planSteps.ts |
| GET /api/tasks/{id}/evidence | evidence.ts |
| GET/PUT /api/tasks/{id}/outline | outline.ts |
| POST /api/tasks/{id}/outline/confirm | outline.ts |
| GET /api/tasks/{id}/slides | slides.ts |
| GET /api/tasks/{id}/slides/{index} | slides.ts |
| POST /api/tasks/{id}/slides/{index}/regenerate | slides.ts |
| GET/PUT /api/settings | settings.ts |
| POST /api/settings/test | settings.ts |

---

## 验收对照

| 验收项 | 状态 |
|--------|------|
| 右栏逐页幻灯片卡片 + 页码（如 1/8） | ✅ |
| 预览 Tab 16:9 iframe 渲染 html_code | ✅ |
| 代码 Tab 语法高亮 + 复制反馈 | ✅ |
| 设置抽屉 480px，LLM/配图/检索三区 | ✅ |
| 保存成功提示 + 测试连通性 Mock 结果 | ✅ |
| Mock 全流程：新建→对话→大纲→确认→逐页生成 | ✅ |
| 布局对齐 workspace-completed.html | ✅ |
| SSE slide_progress/slide_ready 驱动 UI | ✅ |

---

## 质量门禁

- `npm run type-check` ✅
- `npm run lint` ✅
- `npm run build` ✅

---

## 全流程演示

1. 侧栏「新建任务」
2. 中栏输入 PPT 需求并发送
3. 等待 Agent 阶段卡片 + 大纲出现
4. 点击「确认大纲，开始生成」
5. 右栏幻灯片卡片逐页出现，可切换预览/代码
6. 侧栏底部点击「本地用户」打开设置抽屉，保存/测试连通性
7. 或直接访问 `mock-task-001` 查看完成态（8 页幻灯片）
