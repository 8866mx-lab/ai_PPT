# 项目经验

> 当前项目长期有效的经验。  
> Developer / Tester / Bugfix 在任务完成后维护本文件。

---

## Harness 系统经验摘要

新项目开始时，Developer / Tester / Bugfix 需要同时参考：

- 当前项目经验：`.sdd/experience.md`
- 系统级经验：`<Harness 根目录>/memory/harness-experience.md`

---

（项目经验将在开发过程中追加）

### T-002-fix: 六阶段 Agent 卡片 + 大纲要点
- **陷阱**：聚合卡片（任务理解/Planner 规划/证据归纳/大纲）无法满足 AC #3 要求的六阶段独立卡片；验收标准中的 UI 元素清单必须逐条对照，不能仅对齐原型 HTML 的简化展示。
- **经验**：用 `AGENT_STAGES` + `getStageState(status, task.status)` 统一驱动卡片可见性与 pending/running/done；`streamMessage` 用于澄清/素材收集等无结构化数据的阶段内容。
- **避坑**：大纲 Tree 的 `titleRender` 须从 `OutlinePage.bullet_points` 渲染要点，不能只在 `index + title` 层展示。

---

### T-002 / T-003: Task Stream + SlidePanel + Mock 总线
- **经验**：Mock SSE 用 `subscribeTaskStream` + `setTimeout` 链驱动状态机，比 axios 拦截器更易维护；组件通过 `connectTaskStream` 统一订阅，真实模式切 EventSource 无需改 UI。
- **经验**：`react-syntax-highlighter` 的 Prism 变体体积较大（build 约 1.4MB），后续可考虑动态 import 做 code-split。
- **避坑**：Mock handler 返回前必须显式 map DTO；内部 `TaskRuntimeData` 可含额外字段但不得泄露到响应体。
- **避坑**：`useWorkspaceStore.handleStreamEvent` 中对 `event.data` 需用 `'status' in data` 窄化类型，避免 TS 报联合类型属性不存在。

---

### T-004 / T-005 / T-006: 后端基础设施
- **陷阱**：直接 `python scripts/init_db.py` 时 sys.path 首项为 `scripts/`，`PYTHONPATH=..` 指向项目根仍找不到 `backend/src`；须在 `init_db.py` 顶部将 `backend/` 加入 `sys.path`（`Path(__file__).resolve().parent.parent`）。
- **陷阱**：health 路由返回类型标注为 `dict` 会导致 FastAPI ResponseValidationError；应使用 `response_model=APIResponse[...]` 或直接返回 `APIResponse` 而不标注 dict。
- **陷阱**：mypy 扫描 `backend/src` 时会 follow import 进入 `pycore/`；在 pyproject.toml 中对 `pycore.*` 设置 `follow_imports = "skip"`。
- **经验**：SQLite 相对路径必须在 `session.py` 中解析为基于 `backend/` 的绝对路径并 `mkdir(parents=True)`，避免 `cd backend` 启动时路径漂移。
- **经验**：测试库用 `:memory:` + `app.dependency_overrides[get_db]` 注入，pytest 后业务库 seed 不受影响。
- **避坑**：MVP 无认证，`deps.py` 不要保留 pycore 模板中的 `get_current_user` / `require_admin`。

### T-005-fix: init_db.py 直接执行路径
- **陷阱**：验收命令 `cd backend && PYTHONPATH=.. $PY scripts/init_db.py` 失败，因 `PYTHONPATH=..` 是项目根而非 `backend/`，`src` 包无法解析。
- **经验**：在 `scripts/init_db.py` 导入 `src.*` 前，用 `sys.path.insert(0, str(Path(__file__).resolve().parent.parent))` 将 `backend/` 加入路径；`python -m scripts.init_db` 与直接执行脚本两种方式均可用。
- **避坑**：pycore 项目所有 `backend/scripts/*.py` 若使用 `src.*` 导入，须同样处理 sys.path，不能仅依赖 `PYTHONPATH=..`。

---

### T-001: 工作台三栏布局 + 侧栏任务列表 Mock
- **陷阱**：前端目录存在前次运行残留文件（TaskSidebar.tsx / SlidePanel.tsx / TaskStream.tsx / SettingsDrawer.tsx / App.tsx），type-check 时报错；须先清理再验证。
- **陷阱**：`tsconfig.node.json` 被 `tsconfig.json` `references` 时，必须设 `composite: true`，不能只设 `noEmit: true`，否则 tsc 报 TS6306。
- **陷阱**：ESLint 9 flat config 中 `typescript-eslint`（无 `@` 前缀的平整 API 包）可能未在 npm install 时自动拉取；改用 `@typescript-eslint/eslint-plugin` + `@typescript-eslint/parser` 直接配置可规避该依赖。
- **陷阱**：ESLint 的 `globals.browser` 不含 Node.js 全局（`process`、`__dirname`），若 `eslint.config.js` 扫描到 `vite.config.ts` 需要同时引入 `globals.node`。
- **经验**：Mock 内部实体（`MockTaskEntity`）应比 DTO 多出 `style/audience/current_slide_index` 等字段，但 handler 必须按 endpoint 显式 map 成 DTO，避免额外字段泄露给页面。
- **避坑**：后续新增组件时注意不要与已删除的残留文件同名；每次开发前 `dir /B` 检查 components/ 目录确认无孤立文件。


---

### T-001：工作台三栏布局 + 侧栏任务列表 Mock

- **陷阱**：tsconfig.json 中未配置 `"types": ["vite/client"]` 导致 `import.meta.env` 报 TS2339 错误；需在 `compilerOptions` 中显式加入。
- **经验**：PowerShell 不支持 `&&` 连接符，需用 `;` 分隔命令；npm 需要通过 `$env:PATH = "D:\node;" + $env:PATH` 或绝对路径引用。
- **避坑**：Vite config 读取 `.env` 中 `VITE_BACKEND_PROXY_TARGET` 来切换代理目标，Agent 端口 5199/8099 与用户门禁端口 5175/8003 通过此变量隔离，不要在 vite.config.ts 中写死端口。
- **Mock 规则**：内部 MockEntity 可有额外字段（`style`, `audience`），但 handler 返回前必须 map 到 endpoint DTO，禁止直接返回实体。

---

### T-008 / T-009: 系统设置 + 消息/文件闭环
- **陷阱**：`main.py` 同时 `import settings`（路由模块）和 `settings = get_app_settings()` 会遮蔽模块，导致 `settings.router` 变成 `AppSettings.router` AttributeError。
- **陷阱**：给 `UploadedFile` 新增 `created_at` 后，已有 `app.db` 不会自动加列，`INSERT ... RETURNING created_at` 报 OperationalError；须 `migrate.py` 做 SQLite ALTER TABLE。
- **经验**：settings 以 SQLite 为权威源，PUT 后 `sync_runtime_settings()` 刷新 ConfigManager；启动时也从 DB 同步一次。
- **经验**：文件上传后写 `evidence_sources(type=file_parse)`，图片仅元数据摘要；GET files 供刷新后恢复输入区文件标签。
- **避坑**：`POST /api/settings/test` 所有 httpx.AsyncClient 必须 `trust_env=False`；缺 Key 时返回明确 `API Key 未配置`，不静默成功。

---

### T-010: Agent 状态机 + SSE 推送 + LLM/检索适配层

- **陷阱**：SSE 流 endpoint 在测试中会无限阻塞 — `async with test_client.stream(...)` 会等待 generator 终止，而 generator 在 `asyncio.wait_for(q.get(), timeout=15)` 上循环不终止；需用注入 sentinel（`_close_streams`）的方式或跳过流消费测试，测 404 等可非流式验证的行为。
- **陷阱**：`ruff --fix` 会自动重写 try-except-pass 为 `contextlib.suppress`，并修改 import 排序，导致 StrReplace 定位失败；在 `ruff --fix` 后需重新读取文件再做精确替换。
- **经验**：SSE endpoint 应先检查 task 是否存在（session.get），不存在时返回 JSONResponse 404，避免对无效 task_id 建立永久空订阅。
- **经验**：`/plan-steps` 和 `/evidence` endpoint 在同一 session 中直接查询比调用 `agent_service` 的独立 session 函数更适合测试隔离（测试 override 的 session 能覆盖到）。
- **避坑**：pytest 从项目根运行时，必须 `$env:PYTHONPATH = "backend/"` 且 `cd project_root`；不要从 `backend/` 子目录运行，否则 `pycore` 不在 sys.path。

---

### T-010: Agent 状态机 + SSE + LLM/检索适配层

- **陷阱**：SSE 路由返回类型 `StreamingResponse | JSONResponse` 被 FastAPI 误解为 response_model，加载时抛 `FastAPIError: Invalid args for response field`；必须显式加 `response_model=None`。
- **陷阱**：`test_settings.py` 中 `PUT /api/settings` 调用 `sync_runtime_settings()` 修改全局 ConfigManager 单例；后续测试触发 Agent 时会使用这些 "测试 Key" 对真实外部 URL 发起 HTTP 请求，引发 90s httpx 超时挂起。根因是 ConfigManager 全局状态跨测试污染。
- **经验**：在 conftest.py 中加 `autouse=True` 的 `reset_config_after_test` 夹具，在每个测试结束后用 `load_from_dict` 将 ConfigManager 恢复到测试前快照，彻底阻断跨测试污染。
- **经验**：Agent 背景任务测试技巧：使用 `monkeypatch.setattr("src.services.agent_service.async_session_maker", test_sm)` 将 DB 操作重定向至测试内存 DB；然后直接 `await run_agent(...)` 而不用 `start_agent_task`（后者是 fire-and-forget，pytest 会等待其完成导致额外延迟）。
- **经验**：SSE 流测试技巧：预填一个包含事件 + None 哨兵的 asyncio.Queue，用 monkeypatch 替换 `subscribe_task_stream`，使生成器立即消费完毕关闭，避免 httpx 无限等待。
- **避坑**：conftest 中同步 generator fixture 的返回类型应标注 `Generator[None, None, None]`（来自 `collections.abc`），不能标注 `AsyncGenerator`，否则 mypy 报 `[misc]` 错误。
- **避坑**：pytest 必须从项目根目录以 `PYTHONPATH=backend` 运行（`pyproject.toml testpaths=["backend/tests"]`），不能在 `backend/` 子目录里跑。

---

### T-007: 任务 CRUD + 会话搜索
- **陷阱**：FastAPI 路由若标注 `response_model` 同时返回 `error_response(...)` 元组，会触发 ResponseValidationError；404 应使用 `JSONResponse` + `response_model=None`。
- **经验**：分页响应须按 api-contracts 扁平结构 `{items, total, page, page_size}` 构造，不要用 pycore `paginated_response` 的嵌套 pagination 对象。
- **经验**：`ui_step` 从 `status` 映射即可，与前端 `statusToUiStep` 保持一致；`created`/`failed` 映射为 1。
- **避坑**：中文 keyword 联调测试 URL 须 `urllib.parse.quote`，否则 ASCII 编码失败。

---

### T-010: Agent 状态机 + SSE + LLM/检索适配层
- **陷阱**：`agent_service.get_plan_steps_data()` 内部使用 `async_session_maker()` 直接创建会话，绕过了 pytest 的 `dependency_overrides[get_db]` 注入，导致测试写入 test_engine 的数据对 API 路由不可见（返回空列表）。
- **修复**：将 plan-steps 和 evidence 的 DB 读取移到路由 handler 中，使用 FastAPI 注入的 `session: AsyncSession = Depends(get_db)`，确保测试和运行时均使用同一会话。
- **陷阱**：SSE 流式测试（`async with test_client.stream(...)`）在 httpx `ASGITransport` 中无法正常退出——生成器持续阻塞在 `asyncio.wait_for(q.get(), timeout=15)`，导致 pytest 挂起 15 秒以上。
- **修复**：SSE 内容类型测试改为仅测试 404 路径（不触发生成器），完整 SSE 流式测试记录为需要真实 server 的集成测试。
- **陷阱**：StrReplace 追加路由时导致 task.py 出现重复路由定义（F811），并带来不可预期的路由匹配行为。
- **修复**：重写整个 tasks.py 文件，清除重复内容。
- **经验**：Agent 后台任务使用 `async_session_maker()` 独立会话是正确模式（不依赖 request 生命周期）；但读取接口应通过 `Depends(get_db)` 保证可测性。
- **经验**：LLM fallback 必须在 `chat_completion()` 内部处理（不抛出异常），agent 状态机才能在无 Key 时仍跑完全流程。
- **避坑**：`asyncio.TimeoutError` 在 Python 3.11+ 是 `TimeoutError` 的别名，ruff UP041 要求直接用 `TimeoutError`。
- **避坑**：`logger.warning/error()` 关键字参数不能用 `message=`（与 Logger.warning 第一个位置参数冲突），改用 `detail=`、`error_msg=` 等。

---

### T-011 / T-012 / T-013: 大纲管理 + 幻灯片生成 + 局部重生成

- **陷阱**：测试夹具 `task_with_slides` 若调用 `async_session_maker()`（全局单例，指向真实业务库）写入 Slide，测试客户端通过 `dependency_overrides[get_db]` 使用的是 in-memory test DB，两者不同，导致 GET /slides 返回空列表（assert total==1 FAIL）。
- **修复**：测试夹具改为接受 `test_engine: AsyncEngine` 参数，用 `async_sessionmaker(test_engine)` 创建 session 写入，与 test_client 使用同一 DB。
- **经验**：任何需要预置数据库行的测试夹具，都必须使用 `test_engine` 而非全局 `async_session_maker()`。
- **避坑**：`_emit_status` 内部已用 `from src.utils.status_mapping import status_to_ui_step` 本地 import，同时在模块顶部若有同名 import 会触发 ruff F811（重定义）。统一在顶部 import，`_emit_status` 内删掉本地 import。
- **避坑**：slide_service.py 中 `from datetime import datetime, timezone` 若只用于本地 fallback（实际 confirmed_at 在路由层计算），会触发 ruff F401（unused import）；保持 import 与实际使用一致。

### T-011（返工）: 大纲标题编辑 + 确认后只读提示
- **陷阱**：后端 PUT outline 已可用，但 `TaskStream` 大纲树 `renderOutlineRow` 只读且无「保存修改」；确认后 409 未映射到 UI。
- **经验**：标题用 `localPages` + inline `Input`，显式「保存修改」调 `updateOutline`；只读标题点击或 PUT 409 时 `message.warning('大纲已确认，不可编辑')`。
- **避坑**：integration 任务不能只实现 service 导出，必须在验收入口（大纲树、handleSend）grep 确认 API 被调用。

### T-013（返工）: Task Stream 消息触发局部重生成
- **陷阱**：`slideService.regenerateSlide` 已实现但 `handleSend` 仅调 `sendMessage`，完成态消息不触发重生成。
- **经验**：`completed` 态发送后用 `/第\s*(\d+)\s*页/` 解析页码，再调 `regenerateSlide`；`task.status=regenerating` + `currentSlideIndex` 驱动目标 `SlideCard` overlay「重新生成中…」；完成后 SSE + `loadWorkspace` 刷新 assistant 气泡。
- **避坑**：[SYSTEM] 建议更新规则 — Developer 完成 API 后必须在 acceptanceCriteria 对应前端入口 grep 验证 service 函数被 import 并调用。

---

### T-010: 证据归纳卡片 sources / skip 提示（返工）
- **陷阱**：后端 GET /evidence 已返回 `sources`（含 `title=联网检索已跳过` 哨兵），但 `TaskStream.tsx` summarizing 分支只 map `summary_points`，验收标准 #4 FAIL。
- **经验**：skip 检测对齐后端哨兵（`title === '联网检索已跳过'` 或含「检索已跳过」）；卡片内显示验收文案「跳过联网检索」，非 skip 的 `sources` 单独列表渲染。
- **避坑**：integration 任务前后端都要在阶段卡片消费 API 全字段，不能只接 endpoint 不渲染响应体。
