# Bug 修复报告：澄清卡片提交后无响应

## 用户原话

> 澄清卡片提交后，还是没有任何响应了，问题出在哪里，是大模型api调用出错了吗

## 经验回查

- **有相关经验**：澄清提交后 Timeline 停滞、planSteps 竞态（experience.md §澄清卡提交）
- **重复犯错**：`ConfirmationCard` 的 `FAILED_RETRYABLE` 分支已实现，但 `TaskStream` 仅在 `confirmationKind` 非空时挂载组件，失败态从未展示

## 问题分析

### 现象
澄清卡提交后，中栏下方空白，无 Planner 时间线、无错误提示。

### 根因（非 LLM API 为主）

1. **后端 orchestrator 在 Research 阶段提交失败**
   - `run_research_pipeline` 经 `_emit_status` 在独立 session 中已将任务推进到 `EVIDENCE_READY`
   - `_commit_node_output` 使用 orchestrator 内**过期 snapshot**（仍为 `REQUIREMENT_CONFIRMED`），再次 `→ EVIDENCE_READY` 触发守卫：`跳过调研必须设置 researchSkipped=true`
   - 该异常发生在 `_execute_node_with_retry` 之外，未写入 `FAILED_RETRYABLE`，仅打日志

2. **数据库连接池耗尽**（任务 `8efa4179…`）
   - `last_error`: `QueuePool limit of size 5 overflow 10 reached`
   - orchestrator 在 LLM 长任务期间持有 session；多任务 + SSE 并发占满连接

3. **前端未展示失败卡**
   - `confirmationKindFromSnapshot` 在 `FAILED_RETRYABLE` 返回 `null`
   - `TaskStream` 条件 `confirmationKind && …` 导致 `ConfirmationCard` 不渲染

## 修复

| 文件 | 修改 |
|------|------|
| `orchestrator.py` | commit 前 `session.refresh`；`_commit_node_output` 失败写入 `FAILED_RETRYABLE` |
| `session.py` | 扩大连接池 `pool_size=10` / `max_overflow=20` |
| `stageMapping.ts` | `shouldShowControlCard` |
| `TaskStream.tsx` | 失败/暂停态展示 `ConfirmationCard` |

## 验证

- `npm run test -- --run`
- 重启后端后：提交澄清 → 应出现 Planner 时间线；若失败应显示「生成失败」+ 重试

## experience.md 更新

见项目 `.sdd/experience.md` 新增条目。
