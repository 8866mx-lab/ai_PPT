# 测试报告：T-004 后端基础设施：pycore 框架引入 + 工具链配置

**测试时间**：2026-06-07 15:45
**Tester Agent ID**：tester（合并验证 T-004/T-005/T-006）

## 结果：PASS

## 验收标准逐条验证

| # | 标准 | 结果 | 说明 |
|---|------|------|------|
| 1 | backend/src/main.py 使用 pycore.api.APIServer 创建应用，不是自己重写的 FastAPI() 实例 | PASS | `main.py` 使用 `APIServer` + `APIConfig`，`app = server.app`；全项目 `backend/src` 无 `FastAPI(` 直接实例化 |
| 2 | backend/src/core/config.py 使用 pycore.core.ConfigManager，无任何硬编码密钥或 URL | PASS | `ConfigManager` + `EnvConfigLoader` 从 `backend/.env` 加载；字段默认值为空字符串或公开文档 URL，未发现 API Key；grep 无密钥泄露 |
| 3 | 项目根 pyproject.toml 已配置 ruff、mypy、pytest，质量检查范围限定在 backend/src 和 backend/tests | PASS | `pyproject.toml` 含 `[tool.ruff]`、`[tool.mypy]`、`[tool.pytest.ini_options]`，`testpaths = ["backend/tests"]` |
| 4 | $PY -m ruff check backend/src 执行通过（无报错） | PASS | 命令输出：`All checks passed!` |
| 5 | $PY -m mypy backend/src 执行通过（无类型错误） | PASS | 命令输出：`Success: no issues found in 15 source files` |
| 6 | backend/.env.example 存在，包含全部配置字段说明 | PASS | 含 LLM_PROVIDER、LLM_API_KEY、LLM_BASE_URL、LLM_MODEL、IMAGE_PROVIDER、IMAGE_API_KEY、IMAGE_MODEL、SEARCH_API_KEY |
| 7 | CORS 中间件已注册，允许 http://localhost:5175 和 http://localhost:5199 跨域请求 | PASS | `config.py` 定义 `CORS_ORIGINS` 含 5175/5199；`main.py` 传入 `APIServer`；实测 OPTIONS/GET 预检 `Origin: http://localhost:5175` 返回 `Access-Control-Allow-Origin: http://localhost:5175` |

## 质量门禁（technicalChecks 抽检）

| 检查项 | 结果 |
|--------|------|
| ruff backend/src backend/tests | PASS |
| mypy backend/src backend/tests | PASS |
| backend/.env 在 .gitignore | PASS（`.gitignore` 含 `backend/.env`） |
| pycore/ 不在质量门禁范围 | PASS（仅扫描 backend/src、backend/tests） |
