# 测试报告：T-012 幻灯片生成全链路 + 配图适配层功能闭环

**测试时间**：2026-06-07
**Tester Agent ID**：tester

## 结果：PASS（降级验收）

## 公共质量门禁（合并验证）

| 检查项 | 结果 | 说明 |
|--------|------|------|
| pytest（51 passed / 3 skipped） | PASS | 含 outline/slides/regenerate 用例 |
| ruff | PASS | All checks passed |
| mypy | PASS | Success: 45 source files |
| frontend build | PASS | 生产构建成功 |
| 8099 联调 | PASS | confirm 后 13s 内生成 1 页 slide；GET slides 返回 items |

## 外部 Key 状态（降级标注）

| Key | 状态 | 影响 |
|-----|------|------|
| LLM_API_KEY | 已配置 | 幻灯片 HTML 由 LLM 生成（或 fallback） |
| IMAGE_API_KEY | **缺失** | **降级验收**：`image_adapter.py` 使用 placeholder data URI，生成不中断 |
| SEARCH_API_KEY | 缺失 | 不影响本任务 |

> 本任务未宣称真实配图服务联调通过；配图路径为 placeholder 降级。

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | 大纲确认后右栏幻灯片卡片依次出现（SSE slide_ready） | PASS | confirm 后 GET slides total 从 0→1；`useWorkspaceStore.handleStreamEvent` 监听 slide_ready 并 refreshSlides |
| 2 | 预览 Tab 16:9 渲染 HTML，内容与大纲对应 | PASS | `SlideCard.module.css` `aspect-ratio: 16/9`；iframe `srcDoc={slide.html_code}` |
| 3 | 代码 Tab + 复制按钮 | PASS | `SlideCard.tsx` 语法高亮 + 复制反馈「已复制」 |
| 4 | 生成期间步骤 ⑤ 高亮，完成后切 ⑥ | PASS | confirm 后 ui_step=5；生成完成后 task.status→completed 映射 ui_step=6（status_mapping + SSE status 事件） |
| 5 | 配图 Key 未配置仍可生成（占位图） | PASS | settings `image_api_key_set=false`；8099 联调仍产出 slide；`image_adapter.py` 缺失 Key 时返回 `_PLACEHOLDER_DATA_URI` |

## technicalChecks

| 检查项 | 结果 |
|--------|------|
| VITE_USE_MOCK=false SlidePanel 走真实 GET slides | PASS |
| httpx trust_env=False（image/llm） | PASS |
| 配图失败 placeholder 不抛未捕获异常 | PASS |
| Verifier 最多 2 次重试 | PASS（代码审查 `slide_service.py`） |
| GET slides 响应格式 | PASS（pytest + 8099） |
| SSE slide_ready 推送 | PASS |
| pytest / ruff / mypy | PASS |

## 超出范围发现（不影响当前任务判定）

| # | 问题 | 所属模块 | 建议处理方式 |
|---|------|---------|------------|
| 1 | T-013 前端未调用 regenerateSlide | T-013 | 见 test-T-013.md |
