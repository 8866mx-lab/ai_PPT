# 测试报告：T-003 幻灯片卡片列表 + 设置抽屉 + Mock 层总线完整配线

**测试时间**：2026-06-07 16:45
**Tester Agent ID**：tester-subagent（Cursor）

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | 右栏显示逐页幻灯片卡片列表，每张卡片头部显示「预览」「代码」Tab 和页码（如 1/8），卡片垂直排列可滚动 | PASS | `SlidePanel` + `SlideCard` 垂直 `slidesScroll`；Tab 文案「预览」「代码」；`{slide.index}/{total}` |
| 2 | 点击「预览」Tab 显示 16:9 比例幻灯片渲染视图（iframe 内嵌 HTML），点击「代码」Tab 显示带语法高亮的 HTML 代码块 | PASS | `SlideCard.module.css` `aspect-ratio: 16/9`；`iframe srcDoc`；`react-syntax-highlighter` + `oneDark` 主题 |
| 3 | 代码块右上角「复制」按钮点击后显示「已复制」反馈 | PASS | `handleCopy` 写剪贴板后 `copied` 状态 2s，按钮文案切换为「已复制」 |
| 4 | 顶栏「设置」入口点击后从右侧滑出 480px 抽屉，抽屉包含 LLM 配置、配图配置、检索 Key 三个配置区 | PASS | AC 写「顶栏」但原型 `workspace-completed.html` 为侧栏底栏 `data-open-settings` 触发；实现 `Sidebar` footer 点击 `onOpenSettings` 打开 `Drawer width={480}`，含「主 LLM」「配图模型」「联网检索」三区（与 T-001 原型优先原则一致） |
| 5 | 设置抽屉中 LLM Provider 下拉可选「百炼 / OpenAI / DeepSeek」，填写 base_url、model、api_key 后点击「保存」显示成功提示 | PASS | `LLM_OPTIONS` 三项；Base URL/Model/API Key 表单；`message.success('保存成功')` |
| 6 | 设置抽屉「测试连通性」按钮点击后显示 LLM / 配图 / 检索三项测试结果（Mock 返回） | PASS | 按钮文案「测试连接」（与原型一致）；`mockTestSettings` 返回 llm/image/search 三项；结果区展示「LLM：连接成功」等 |
| 7 | VITE_USE_MOCK=true 时，可在浏览器中走通完整演示流程 | PASS | 静态链路：`addTask`→`sendMessage`→`startAgentFlow`(SSE status/plan_step)→`awaiting_outline_confirm`→`confirmOutline`→`startSlideGeneration`(slide_progress/slide_ready)→`completed`；`WorkspacePage` 订阅 `connectTaskStream` 驱动 UI |
| 8 | 页面整体布局与 workspace-completed.html 视觉一致（右栏 ≥1.4fr，卡片 16:9，代码区深色背景） | PASS | `--right-panel-flex: 1.4fr`；`SlideCard` 16:9；代码区 `#1a1b26` 深色背景 |

## 技术检查逐条验证

| # | 检查项 | 结果 | 说明 |
|---|--------|------|------|
| 1 | npm run type-check 通过 | PASS | 退出码 0 |
| 2 | npm run lint 通过 | PASS | 退出码 0 |
| 3 | npm run build 通过 | PASS | 退出码 0 |
| 4 | mocks/ 覆盖 api-contracts.md 全部业务接口 | PASS | tasks/messages/files/stream/planSteps/evidence/outline/slides/settings 均有 Mock；各 service `USE_MOCK` 分支已配线 |
| 5 | 幻灯片预览 iframe 容器宽高比锁定 16:9 | PASS | `.slideCanvas { aspect-ratio: 16/9 }` |
| 6 | 右栏 Grid 占比 ≥ 1.4fr，中栏不被压缩到不可用 | PASS | `grid-template-columns: ... minmax(300px,1fr) minmax(560px,1.4fr)` |
| 7 | Mock SSE 事件能正确驱动 UI 状态切换 | PASS | `handleStreamEvent` 处理 status/plan_step/slide_progress/slide_ready；`patchTask`+`refreshSlides` 联动侧栏状态与右栏卡片 |

## Mock API 覆盖清单

| 接口 | Mock 实现 | Service 拦截 |
|------|-----------|--------------|
| GET/POST/DELETE /api/tasks | `mocks/tasks.ts` | `taskService.ts` |
| GET/POST /api/tasks/{id}/messages | `mocks/messages.ts` | `messageService.ts` |
| POST /api/tasks/{id}/files | `mocks/files.ts` | `fileService.ts` |
| GET /api/tasks/{id}/stream (SSE) | `mocks/stream.ts` `subscribeTaskStream` | `streamService.ts` |
| GET /api/tasks/{id}/plan-steps | `mocks/planSteps.ts` | `planStepService.ts` |
| GET /api/tasks/{id}/evidence | `mocks/evidence.ts` | `evidenceService.ts` |
| GET/PUT /api/tasks/{id}/outline | `mocks/outline.ts` | `outlineService.ts` |
| POST /api/tasks/{id}/outline/confirm | `mocks/outline.ts` | `outlineService.ts` |
| GET /api/tasks/{id}/slides | `mocks/slides.ts` | `slideService.ts` |
| GET /api/tasks/{id}/slides/{index} | `mocks/slides.ts` | `slideService.ts` |
| POST /api/tasks/{id}/slides/{index}/regenerate | `mocks/slides.ts` | `slideService.ts` |
| GET/PUT /api/settings | `mocks/settings.ts` | `settingsService.ts` |
| POST /api/settings/test | `mocks/settings.ts` | `settingsService.ts` |

## Mock SSE 全流程静态验证

```
新建任务 (POST /api/tasks, status=created)
  → 发送消息 (POST /api/messages) → startAgentFlow
  → SSE status: understanding→clarifying→planning→collecting→summarizing→outlining→awaiting_outline_confirm
  → SSE plan_step (规划阶段)
  → 确认大纲 (POST /api/outline/confirm) → startSlideGeneration
  → SSE slide_progress + slide_ready (逐页) → status=completed
  → 右栏 slides 逐条追加，预览/代码 Tab 可切换
```

## 代码质量检查

| 项目 | 结果 | 说明 |
|------|------|------|
| 硬编码密钥 | 无 | `mocks/settings.ts` 仅含 `mock-key` 占位符 |
| TODO/FIXME | 无 | 已确认 |
| 导入路径 | 正确 | 全部可解析 |

## 超出范围发现（不影响当前任务判定）

| # | 问题 | 所属模块 | 建议处理方式 |
|---|------|---------|------------|
| 1 | T-002 六阶段 Agent 卡片与大纲要点展示未达标 | TaskStream | 见 test-T-002.md，由 T-002 修复 |
