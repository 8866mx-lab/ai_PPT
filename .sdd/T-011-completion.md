# T-011 完成报告：大纲管理 + 大纲确认功能闭环

## 修改/新增文件

**后端：**
- `backend/src/models/outline.py` — OutlinePageItem / OutlineData / OutlineUpdateRequest / OutlineUpdateData / OutlineConfirmData
- `backend/src/api/routers/tasks.py` — 新增 GET/PUT `/outline`、POST `/outline/confirm`、GET `/slides`、GET `/slides/{index}`、POST `/slides/{index}/regenerate`

**测试：**
- `backend/tests/test_outline_slides.py` — T-011/T-012/T-013 全部路由测试

**前端（已在 T-002/T-003 实现 Mock，服务层已支持真实 API）：**
- `frontend/src/services/outlineService.ts` — 已有 `VITE_USE_MOCK=false` 分支走真实 API，无需修改

## 质量门禁结果

- `ruff check backend/src backend/tests` ✅ All checks passed
- `mypy backend/src backend/tests` ✅ Success: no issues found in 45 source files
- `pytest backend/tests -x` ✅ 51 passed, 3 skipped
- `tsc --noEmit` ✅ 通过
- `eslint src` ✅ 通过
- 真实业务库 `backend/data/app.db` tables/settings 完整未污染

## 功能说明

- `GET /api/tasks/{id}/outline`：从 `outline_pages` 读取，按 sort_order/index 排序
- `PUT /api/tasks/{id}/outline`：整体替换（DELETE + INSERT），检查 task.status 是否在确认状态集合中，已确认返回 409
- `POST /api/tasks/{id}/outline/confirm`：验证大纲非空（422），设 status=slide_planning，调 `slide_service.start_slide_generation()`（fire-and-forget），返回 confirmed_at
- 确认状态集合：`slide_planning | asset_matching | generating_html | verifying | completed | regenerating`

**本功能已完成，等待 Orchestrator 调度 Tester 验证。**
