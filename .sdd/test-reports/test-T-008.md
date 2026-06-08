# 测试报告：T-008 系统设置功能闭环

**测试时间**：2026-06-07
**Tester Agent ID**：tester-subagent

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | 用户打开设置抽屉，看到当前 LLM/配图/检索配置状态（Key 已设置显示「已配置」，未设置显示「未配置」），数据来自真实后端 | PASS | `GET /api/settings` 8099 返回 `llm_api_key_set`/`image_api_key_set`/`search_api_key_set` 布尔字段，无明文 Key；`SettingsDrawer` 打开时调用 `getSettings()`（`VITE_USE_MOCK=false` 走真实 API）；已设置 Key 时密码框显示 `••••••••`，未设置时为空（与原型 password 占位一致） |
| 2 | 用户在设置抽屉填写 LLM Provider、base_url、model、api_key 后点击「保存」，显示「保存成功」提示，刷新页面后配置信息仍存在 | PASS | `PUT /api/settings` 返回 `saved:true`；再次 `GET` 可见 `llm_model` 持久化（联调 marker `tester-3f53a287`）；`backend/data/app.db` settings 表有对应行；前端 `handleSave` 成功时 `message.success('保存成功')` |
| 3 | 用户点击「测试连通性」，页面显示 LLM/配图/检索三项测试结果（连接成功或失败原因），测试结果来自后端真实发起的测试请求 | PASS | `POST /api/settings/test` 返回三项 `ok`/`message`；缺 Key 时 image/search 返回 `API Key 未配置`（pytest 断言通过）；`settings_service.py` 全部 `httpx.AsyncClient(trust_env=False)`；`SettingsDrawer.handleTest` 展示 LLM/配图/检索结果行 |

## 技术门禁验证

| 检查项 | 结果 | 证据 |
|--------|------|------|
| VITE_USE_MOCK=false 不走 Mock | PASS | `frontend/.env` 为 false；`settingsService.ts` 仅 `=== 'true'` 时走 mock |
| GET Key 脱敏 | PASS | 响应仅 `*_key_set` boolean，无 `llm_api_key` 明文 |
| PUT 写入 SQLite + 内存同步 | PASS | `update_settings` commit 后 `sync_runtime_settings`；DB 可查 provider/model |
| POST test trust_env=False | PASS | `settings_service.py` 4 处 `trust_env=False`；pytest mock 断言通过 |
| 缺 Key 明确错误 | PASS | `_test_llm/_test_image/_test_search` 首行检查返回 `API Key 未配置` |
| pytest | PASS | 17 passed（含 settings 4 项） |
| ruff | PASS | All checks passed |
| mypy | PASS | Success: no issues found in 34 source files |
| frontend build | PASS | `tsc --noEmit && vite build` 成功 |
| 真实联调 8099 | PASS | 健康检查、GET/PUT/POST settings/test 全绿 |
| vite proxy / CORS | PASS | `vite.config.ts` `/api`→8099；`CORS_ORIGINS` 含 5175/5199 |
| 测试 DB 隔离 | PASS | `conftest.py` 使用 `:memory:` + `dependency_overrides`；pytest 后 `app.db` 表完整 |
| 密钥泄露 | PASS | 源码与报告无真实 Key |

## 联调证据摘要

```
GET /api/settings → 200, *_key_set booleans
PUT /api/settings → saved:true, GET 后 llm_model 持久化
POST /api/settings/test (image/search 无 Key) → ok:false, message=API Key 未配置
```
