# Bug 修复报告：任务卡在 REQUIREMENT_CONFIRMED + 运行中输入框无暂停态

## 用户原话

> http://127.0.0.1:5175/workspace/93d0b528-21e0-4762-98f4-9333aad4e37e 现在这个任务又出问题了，卡在这里了，不知道什么原因，我到现在任务都还是不流畅，我需要你检查任务流程，做优化，确保我能跑通，而且有交互也不合理，底部输入框，如果任务在运行中，那个提交按钮应该改变状态，变成暂停的样式，然后禁止输入。

- 触发时间：2026-06-29 00:34
- 项目阶段：开发/验收
- 相关：后端 workflow 编排 + 恢复；前端 `TaskStream` 底部输入框

## 经验回查

- 相关条目：
  - 「首条消息后 workflow 静默卡住（高频复发）」——根因是 `asyncio.create_task` 后台任务被 GC。
  - 「样页生成后批量 slide 卡住」「移除主题确认门控」——recovery 仅覆盖 OUTLINE_CONFIRMED / THEME_DRAFTED / slide 批次阶段。
- 结论：本次是同一类「workflow 静默卡住」的**新变体**，但根因不同——不是 GC，而是 **进程重启 + recovery 覆盖盲区**。

## 为什么已有经验仍然犯错

1. 之前修的是「后台任务保活」（GC），没覆盖「worker 进程被 uvicorn `--reload` 中途杀死」这条路径。
2. `recover_stale_tasks()` 历史上只为 OUTLINE_CONFIRMED / THEME_DRAFTED / slide 批次阶段补救，**研究/大纲生成等早期活跃阶段（REQUIREMENT_CONFIRMED、EVIDENCE_READY 等）从未被纳入恢复**，是确定性盲区。
3. 没有「打开任务时自愈」机制，停在盲区阶段的任务只能永久卡住。

## 问题分析

- **现象**：澄清自动提交后只到「正在规划资料收集步骤」，后续无证据、无大纲、无幻灯片，永久停住。
- **DB 状态（修复前）**：`current_stage=REQUIREMENT_CONFIRMED`、`awaiting_clarification=false`、`clarification_submitted=true`、`active_run_id=null`、`lease_owner=null`、`outline_pages=0`、`slides=0`。最后事件是 `RESEARCH_PLANNED`（planner 旁白）。
- **直接原因**：clarification 确认后 `schedule_advance` 调度了 research workflow，但约 10 秒后 uvicorn `--reload` 重启进程，把正在跑（LLM 调用中）的研究协程杀死；planner 旁白已落库，研究执行没完成，任务停在 `REQUIREMENT_CONFIRMED`。
- **根本原因**：① 进程重启/崩溃会中断 in-flight workflow；② `recover_stale_tasks()` 不覆盖早期活跃阶段，重启后没人重新驱动它；③ 没有「打开任务自愈」兜底。
- **附带交互问题**：研究/大纲/设计/逐页等「智能体正在跑」的阶段，前端 `isGenerating` 只认 slide 阶段，导致这些阶段输入框未禁用、按钮也没有暂停态。

## 修复方案

| 文件 | 修改 |
|------|------|
| `backend/src/workflow/orchestrator.py` | 新增 `resume_stalled_task(task_id)`：对停在活跃非门禁阶段、且无存活租约的任务重新驱动（早期阶段 `schedule_advance`，slide 相关委托 `continue_task_generation`）；跳过 paused/cancelled/terminal/failed 与澄清/大纲确认门禁。 |
| `backend/src/workflow/recovery.py` | `recover_stale_tasks()` 增加早期活跃阶段扫描（INTENT_PARSED / REQUIREMENT_CONFIRMED / RESEARCH_PLANNED / RESEARCHING / EVIDENCE_READY / OUTLINE_GENERATED，排除 awaiting 门禁），重启时自动 `schedule_advance`。 |
| `backend/src/api/routers/tasks.py` | `GET /{task_id}/snapshot` 在返回前调用 `resume_stalled_task`（`contextlib.suppress` 包裹，绝不阻塞读取）实现「打开任务自愈」。 |
| `frontend/src/utils/stageMapping.ts` | 新增 `isTaskRunningStage(stage, confirmationKind)`，覆盖完整自动推进阶段（研究→大纲生成→设计→逐页→校验），门禁阶段返回 false。 |
| `frontend/src/components/TaskStream.tsx` | 运行中：输入框禁用 + placeholder 提示「任务正在生成中」；发送按钮替换为**暂停按钮**（调用 `pauseTask`）；PAUSED 时显示**继续按钮**（`resumeTask`）；`handleSend` 守卫改用 `isRunning`。 |
| `frontend/src/components/TaskStream.module.css` | 新增 `.pauseBtn` 样式（warning 色）。 |

## 验证方式

- **后端（已实测）**：删除调试文件触发 `--reload`，新进程启动日志出现：
  - `Recovering stalled active-stage task | task_id=93d0b528... stage=REQUIREMENT_CONFIRMED`
  - `Recovery scan complete | recovered=1`
  - 随后该任务 DB 推进到 `current_stage=OUTLINE_GENERATED` / `awaiting_outline_confirm`，`outline_pages=6`，并产生 `confirmation.required` 事件（正确停在大纲确认门禁）。
- **前端验证**：打开任务，生成进行中时底部按钮显示为暂停图标、输入框灰显禁用；点击暂停 → 阶段变 PAUSED、按钮变继续图标；点击继续恢复推进；停在澄清/大纲门禁时输入可用。
- **类型/Lint**：后端三文件、前端两文件均无 lint 错误。

## experience.md 更新

- 更新「首条消息后 workflow 静默卡住」条目，新增「进程重启/崩溃中断 in-flight workflow」分支与 recovery 覆盖规则。
- 新增「workflow 恢复必须覆盖所有活跃非门禁阶段 + 打开任务自愈」避坑规则。

## 已知遗留（非本次范围）

- uvicorn `--reload` 优雅关闭会等待打开的 SSE `/stream` 连接，导致重启卡在 “Waiting for connections to close”，进而易使 in-flight workflow 被强杀。建议开发态加 `--timeout-graceful-shutdown 5` 或让 SSE 在 shutdown 信号时主动断开。本次通过「重启后自动恢复 + 打开自愈」从结果上消除了它的危害。
