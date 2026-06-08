# T-012 完成报告：幻灯片生成全链路 + 配图适配层功能闭环

## 修改/新增文件

**后端：**
- `backend/src/models/slide.py` — SlideListItem / SlidesListData / SlideDetailData / SlideRegenerateRequest / SlideRegenerateData
- `backend/src/services/image_adapter.py` — 豆包/百炼配图适配层，`httpx.AsyncClient(trust_env=False)`，Key 缺失返回占位 data URI
- `backend/src/services/slide_service.py` — 完整幻灯片生成链路：SlidePlanner（LLM）→配图→HTML 生成（LLM，16:9 section）→Verifier（规则校验，最多 2 次重试）→DB upsert→SSE slide_ready；`start_slide_generation()` 用于从 outline/confirm 启动背景任务
- `backend/src/api/routers/tasks.py` — GET `/slides`、GET `/slides/{index}`

**前端（服务层已就绪）：**
- `frontend/src/services/slideService.ts` — 已有 VITE_USE_MOCK 分支，无需修改

## 质量门禁结果

- `ruff check` ✅  `mypy` ✅  `pytest` ✅ (51 passed)  `tsc` ✅  `eslint` ✅

## 降级策略

- LLM Key 未配置：`llm_adapter.chat_completion()` 返回降级占位内容，HTML 生成继续（fallback HTML）
- 配图 Key 未配置：`image_adapter.generate_image()` 返回 1×1 透明 PNG data URI，不中断生成
- Verifier 失败：最多重试 2 次；重试后仍失败标记 `verify_status=fail`，继续下一页

**本功能已完成，等待 Orchestrator 调度 Tester 验证。**
