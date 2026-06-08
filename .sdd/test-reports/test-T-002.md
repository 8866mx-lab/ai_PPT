# 测试报告：T-002 Task Stream 对话流 + 大纲编辑 Mock

**测试时间**：2026-06-07 16:45
**Tester Agent ID**：tester-subagent（Cursor）

## 结果：FAIL

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | 中栏底部输入框可以输入文字，点击发送后在 Task Stream 中出现用户气泡（右对齐），紧接着出现 AI 助手回复气泡（左对齐） | PASS | `TaskStream.tsx` 渲染 `bubbleUser`（右对齐）/`bubbleAssistant`（左对齐）；`mockSendMessage` 立即写入 user 消息，`startAgentFlow` 在 understanding 阶段（~400ms）推送 assistant 消息；发送后 `getMessages` 刷新列表 |
| 2 | 底部输入区显示文件上传图标，点击后弹出文件选择，已选文件以标签形式展示在输入框上方 | PASS | 附件按钮触发隐藏 `<input type="file">`；`localFiles` 以 `fileTags` 渲染在 `inputArea` 上方（`TaskStream.tsx:393-408`） |
| 3 | Task Stream 区域按阶段顺序显示阶段卡片（理解→澄清→规划→素材收集→证据归纳→大纲），每张卡片有阶段标签和完成状态标识 | FAIL | 实现仅渲染聚合卡片（「任务理解」「Planner 规划」「证据归纳」「大纲 · 待确认」），未按 AC 要求为 6 个阶段各渲染独立卡片及完成状态；`streamMessage` 虽由 SSE 写入 store 但未在 UI 展示 |
| 4 | 计划步骤卡片展示结构化任务清单（步骤名称 + 状态图标 pending/running/done），与 api-contracts.md plan-steps 结构一致 | PASS | `planSteps.map` 渲染 checklist，`checkDotDone`/`checkDotRunning` 对应 done/running；Mock 字段 id/step_index/name/description/status 与契约一致 |
| 5 | 证据归纳卡片展示要点列表和来源标注，格式符合 api-contracts.md evidence 结构 | PASS | `evidence.summary_points` 渲染为列表，附 `（来源：${pt.source}）`；Mock 含 text/source/confidence，为契约子集 |
| 6 | 大纲阶段出现树形大纲卡片：每行显示页码 + 标题 + 要点，支持拖拽排序（视觉反馈），支持增删页行 | FAIL | Ant Design Tree 仅渲染 `index` + `title`（`outlineToTreeData`），`bullet_points` 未展示；拖拽（`draggable`+`onDrop`）和增删（`handleAddPage`/`handleRemovePage`）已实现 |
| 7 | 大纲卡片底部「确认大纲」按钮仅在 Mock status=awaiting_outline_confirm 时可见并可点击，点击后按钮变为加载态 | PASS | `showConfirmBtn = task?.status === 'awaiting_outline_confirm'`；`Button loading={confirming}` |
| 8 | 顶栏步骤条随页面 Mock 状态切换：大纲阶段步骤 ④ 高亮，生成中步骤 ⑤ 高亮，与原型视觉一致 | PASS | `TopBar` 以 `activeTask.ui_step` 驱动；`statusToUiStep` 映射 outlining/awaiting_outline_confirm→4、generating_html 等→5；`TopBar.module.css` 步骤样式与原型 common.css 一致 |

## 技术检查逐条验证

| # | 检查项 | 结果 | 说明 |
|---|--------|------|------|
| 1 | npm run type-check 通过 | PASS | 执行退出码 0 |
| 2 | npm run lint 通过 | PASS | 执行退出码 0，0 警告 |
| 3 | npm run build 通过 | PASS | 执行退出码 0，dist/ 构建成功 |
| 4 | Mock 数据结构与 api-contracts.md 完全一致 | PASS | Message/PlanStep/Evidence/OutlinePage 类型与 Mock 字段均为契约已定义字段子集 |
| 5 | VITE_USE_MOCK=true 时不发出任何真实网络请求 | PASS | 全部 service 在 `USE_MOCK` 分支直接调用 `frontend/src/mocks/*`，不经 axios |
| 6 | 大纲 Tree 数据类型兼容 OutlinePage[] | PASS | `types/outline.ts` 与 `treeDataToOutline` 输出结构符合契约 |

## 如果 FAIL，详情如下

### 问题 1
- **标准**：验收标准 #3 — 六阶段 Agent 卡片
- **现象**：Task Stream 未按「理解→澄清→规划→素材收集→证据归纳→大纲」顺序渲染 6 张独立阶段卡片；SSE 推送的 understanding/clarifying/collecting 等状态无对应可见卡片
- **位置**：`frontend/src/components/TaskStream.tsx`（缺少阶段卡片渲染逻辑）；`frontend/src/stores/useWorkspaceStore.ts:130`（`streamMessage` 未消费）
- **建议修复方向**：为每个 Agent 阶段增加独立 `StageCard` 组件，标签使用 AC 指定中文名，依据 `task.status` 与 SSE `status` 事件标记 done/running/pending；或在现有卡片体系中补齐缺失的「澄清」「素材收集」阶段展示

### 问题 2
- **标准**：验收标准 #6 — 大纲行展示要点
- **现象**：大纲 Tree 每行仅显示页码与标题，`bullet_points` 数组未渲染
- **位置**：`frontend/src/components/TaskStream.tsx:27-40`（`outlineToTreeData`）
- **建议修复方向**：在 Tree `titleRender` 中追加要点列表（如 `bullet_points.join(' · ')` 或子列表），与 api-contracts `OutlinePage` 字段对齐

## 代码质量检查

| 项目 | 结果 | 说明 |
|------|------|------|
| 硬编码密钥 | 无 | 源码无真实 API Key |
| TODO/FIXME | 无 | 已 grep 确认 |
| 导入路径 | 正确 | `@/` alias 正常 |

## 系统级经验

- **类型**：信息对齐
- **问题摘要**：Task Stream 聚合卡片替代了 AC 要求的六阶段独立卡片；大纲 Tree 省略 bullet_points
- **影响范围**：所有 Web 前端 Mock 阶段任务
- **建议规则**：实现 Task Stream / 大纲组件前，必须逐条对照 acceptanceCriteria 中的 UI 元素清单（阶段名、字段展示），不能仅对齐原型 HTML 的简化展示
