# T-013 完成报告：局部重生成功能闭环

## 修改/新增文件

**后端：**
- `backend/src/services/slide_service.py` — `regenerate_single_slide()` / `start_slide_regeneration()`：重跑目标页全链路（SlidePlanner→配图→HTML→Verifier），更新 DB，广播 slide_ready，完成后 status 恢复 completed
- `backend/src/api/routers/tasks.py` — POST `/slides/{index}/regenerate`：设 status=regenerating，fire-and-forget 启动 regen，立即返回 `{index, status: regenerating, ui_step: 5}`

**测试：**
- `backend/tests/test_outline_slides.py` — `test_regenerate_slide_starts`、`test_regenerate_slide_404_task`

**前端（服务层已就绪）：**
- `frontend/src/services/slideService.ts` — `regenerateSlide()` 已有真实 API 调用分支

## 质量门禁结果

- `ruff check` ✅  `mypy` ✅  `pytest` ✅ (51 passed)  `tsc` ✅  `eslint` ✅

## 功能说明

- 只对目标页（`index`）重跑生成，其他页 SQLite 数据不变
- task.status 在后台 regen 期间为 `regenerating`，完成后回 `completed`
- SSE slide_ready 事件在目标页完成后推送，前端凭此刷新对应卡片
- LLM/配图 Key 缺失时降级：使用占位内容/占位图，不抛出未捕获异常

**本功能已完成，等待 Orchestrator 调度 Tester 验证。**
