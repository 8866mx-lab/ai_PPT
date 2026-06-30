# Bug 修复报告：提交输入后没有响应（再次复发）

## 用户原话

> /sdd-bugfix 这个问题又出现了，我都修复了很多次了，还是会出现，我提交输入后，没有响应

截图：新建「未命名任务」，只有一条用户气泡（"给我做一个agent类编排ppt，4页就可以了"），右侧无任何响应、无澄清表单、无 Timeline。

## 经验回查

- 是否已有相关经验：**有**，且为高频复发条目：
  - 「Bugfix: 首条消息后 workflow 静默卡住」（lease 嵌套 + SQLite naive datetime）
  - 「Bugfix: 发送消息后 UI 不自动刷新」（handleSend 时序竞争）
  - 「Bugfix: coordinator_node get_task_snapshot 解包错误」
- 为什么仍然犯错：以往修复都针对**具体异常路径**（时区、lease、解包、前端时序），但都没有命中本次的**真正根因**——后台 workflow 任务被 GC 静默回收。这是一个非确定性问题，每次只修掉当时暴露的那条确定性分支，留下底层的「fire-and-forget 任务无强引用」隐患，所以换个时机就复发。

## 问题分析

- **现象**：提交首条消息后，后端返回 `POST /messages 200 OK`，但之后**完全没有任何 workflow 日志**，前端也停止轮询，UI 永远停在用户气泡。
- **运行时证据**（实时后端日志 terminal 177980）：
  ```
  POST /api/tasks/e2443364.../messages 200 OK   <- 消息已落库
  GET  /messages 200 OK
  GET  /api/tasks 200 OK
  （之后再无任何输出，workflow 段一行日志都没有）
  ```
- **影响范围**：所有经 `schedule_workflow` 调度的后台流程——首条消息（coordinator/澄清）、大纲后续段、主题、逐页批量、resume、retry。
- **直接原因**：`message_service.send_message` → `start_agent_task` → `schedule_advance` → `schedule_workflow` 用 `asyncio.create_task(...)` 启动后台协程，但**没有保存返回的 Task 引用**。
- **根本原因**：asyncio 事件循环只持有 Task 的**弱引用**。未被引用的 Task 可能在任意 `await` 点（DB / LLM 调用）被垃圾回收，导致 workflow 协程半途消失、无异常、无日志。`_scheduled` 集合里存的只是 `task_id` 字符串，并不能锚住 Task 对象。因为 GC 时机不确定，所以表现为「时好时坏、修了又复发」。

## 修复方案

| 文件 | 修改 |
|------|------|
| `src/workflow/workflow_service.py` | ① 新增模块级 `_background_tasks: set[asyncio.Task]` 持有强引用；② `schedule_workflow` 保存 `create_task` 结果到该集合，并用 `task.add_done_callback(_background_tasks.discard)` 在完成后释放；③ `create_task` 包 try/except `RuntimeError`，无运行中事件循环时回滚 `_scheduled` 去抖标记并记录错误，避免该 task 永久卡在「已调度」而再也无法触发。 |

修改说明：这是唯一的后台调度入口（orchestrator.schedule_advance、slide_service.start_slide_generation、agent_service.start_agent_task、resume/retry 全部汇聚到这里），单点修复即可覆盖全部 fire-and-forget 路径。

## 验证方式

- **前端验证**：重启后端后，新建任务并发送首条消息，应稳定出现澄清表单 / Timeline；连续多次新建任务发送，不再出现「无响应」。
- **终端验证**（需重启后端使改动生效，restart 脚本在 `scripts/dev/restart-backend.ps1`）：
  ```powershell
  # 重启后端
  powershell -NoProfile -ExecutionPolicy Bypass -File "Projects_Repo\1\scripts\dev\restart-backend.ps1"
  ```
  提交消息后，后端应出现 workflow 段日志（coordinator/澄清事件），而不是 POST 后即静默。

## experience.md 更新

- 更新「首条消息后 workflow 静默卡住」条目，补充本次真正根因：**fire-and-forget asyncio 任务必须保存强引用**。
- 新增避坑规则：项目内任何 `asyncio.create_task` 的后台任务，必须存入模块级集合保活，完成后用 done callback 清理；禁止裸 `create_task` 丢弃返回值。
