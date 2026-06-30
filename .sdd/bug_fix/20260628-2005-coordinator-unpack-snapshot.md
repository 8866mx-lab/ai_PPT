# Bug 修复报告：新建任务报错 too many values to unpack

## 用户原话

> /sdd-bugfix 无法发起任务了

截图：发送「给我做一个PPT」后 UI 显示「生成失败 — too many values to unpack (expected 2)」。

## 经验回查

- 是否已有相关经验：**无**（同类 unpack 错误未记录）
- 相关经验：Phase 3 将 ParseBriefNode/ClarifyNode 并入 `coordinator_node`
- 为什么仍然犯错：合并 coordinator 时误将 `get_task_snapshot` 当作返回 `(task, snapshot)` 元组，实际 API 只返回 `TaskSnapshot`

## 问题分析

- **现象**：新建任务发送首条消息后立刻 FAILED_RETRYABLE，错误文案为 `too many values to unpack (expected 2)`
- **影响范围**：所有从 INIT 进入 LangGraph 的新任务
- **直接原因**：`coordinator_node` 第 26 行 `_task, snapshot = await get_task_snapshot(...)`
- **根本原因**：`orchestrator.get_task_snapshot` 签名是 `return snap`（单值），与 `_load_snapshot` 的 `(task, snap)` 混淆

## 修复方案

| 文件 | 修改 |
|------|------|
| `workflow/graph/nodes.py` | 改为 `snapshot = await get_task_snapshot(session, task_id)` |

## 验证方式

```powershell
cd backend
$env:PYTHONPATH=".;.."
.\.venv\Scripts\python.exe -m pytest tests/test_workflow_service.py tests/test_langgraph_checkpoint.py -q
```

前端：新建任务 → 发送「给我做一个PPT」→ 应进入澄清或需求确认，不再报 unpack 错误。

## experience.md 更新

见「Bugfix: coordinator_node get_task_snapshot 解包错误」条目。
