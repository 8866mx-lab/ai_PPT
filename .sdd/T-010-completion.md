# T-010 完成报告：Agent 状态机 + SSE + LLM/检索适配层

**完成时间：** 2026-06-07  
**完成状态：** 降级验收（LLM Key 未配置，使用 fallback mock 响应；SEARCH_API_KEY 未配置，跳过检索）

---

## 实现总结

T-010 所有核心组件在 T-008/T-009 开发阶段已由前序任务预先实现。本轮工作重点是：

1. **发现并修复 SSE 路由注解 Bug**：`GET /api/tasks/{id}/stream` 路由返回类型 `StreamingResponse | JSONResponse` 导致 FastAPI 在应用加载时抛 `FastAPIError`，测试无法运行。修复：在装饰器添加 `response_model=None`。

2. **修复全量测试跨测挂起 Bug**：`test_settings.py` 中的 PUT 设置操作修改全局 ConfigManager 单例，后续测试触发 Agent 时使用了"测试 API Key"对真实外部 URL 发起 httpx 请求（90s 超时），导致 CI 挂起。修复：在 `conftest.py` 添加 `autouse=True` 的 `reset_config_after_test` 夹具，每个测试后恢复 ConfigManager 快照。

3. **新增 T-010 专属测试** (`backend/tests/test_agent_sse.py`)：覆盖 SSE 端点、plan-steps、evidence 端点、LLM/检索适配器降级逻辑，以及带 monkeypatched 测试 DB 的完整 Agent 全流程测试。

---

## 已验证组件

| 组件 | 文件 | 状态 |
|------|------|------|
| Agent 状态机（7 阶段）| `backend/src/services/agent_service.py` | ✅ 已实现 |
| SSE 推送（status/plan_step/slide_progress/slide_ready/error）| `backend/src/api/routers/tasks.py` | ✅ 已修复 + 测试 |
| GET /api/tasks/{id}/plan-steps | `backend/src/api/routers/tasks.py` | ✅ 已实现 + 测试 |
| GET /api/tasks/{id}/evidence | `backend/src/api/routers/tasks.py` | ✅ 已实现 + 测试 |
| LLM 适配层（百炼/OpenAI/DeepSeek 可切换）| `backend/src/services/llm_adapter.py` | ✅ 已实现（降级验收） |
| 博查检索适配层 | `backend/src/services/search_adapter.py` | ✅ 已实现（降级验收） |
| httpx trust_env=False | 所有外部 HTTP 调用 | ✅ 合规 |
| Key 缺失明确错误 + fallback | llm_adapter / search_adapter | ✅ 已实现 |
| 前端 VITE_USE_MOCK=false 接真实 SSE | `frontend/.env` + services | ✅ 已配置 |

---

## 质量门禁

| 检查项 | 结果 |
|--------|------|
| `ruff check backend/src backend/tests` | ✅ 通过（1 处 import 排序自动修复）|
| `mypy backend/src backend/tests` | ✅ 通过（40 files, no issues）|
| `pytest backend/tests/` | ✅ 35 passed, 3 skipped, 0 failed（7.0s）|

---

## 降级验收说明

- **LLM Key 未配置**：`llm_adapter.is_using_fallback()` 返回 `True`；所有 LLM 调用返回预定义 fallback 内容；大纲/规划步骤使用占位数据。实际使用需在系统设置中配置 `LLM_API_KEY`。
- **SEARCH_API_KEY 未配置**：跳过联网检索，`evidence_sources` 写入 `summary='检索已跳过'` 记录；Agent 不报错，正常完成。
- **真实联调**：`test_real_llm_chat_completion` 测试仅在 `REAL_API_TEST=1` 环境变量下运行（本轮跳过）。

---

## 修改/新增的文件

- `backend/src/api/routers/tasks.py`（修复 SSE 路由 `response_model=None`）
- `backend/tests/conftest.py`（添加 `reset_config_after_test` autouse fixture）
- `backend/tests/test_agent_sse.py`（新增，11 个 T-010 测试）
- `.sdd/experience.md`（追加 T-010 经验）
- `.sdd/T-010-completion.md`（本文件）
