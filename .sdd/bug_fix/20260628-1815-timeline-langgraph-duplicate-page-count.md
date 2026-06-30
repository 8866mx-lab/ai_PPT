# Bug 修复报告：Timeline 重复消息与 Page Count 缺失（LangGraph 架构）

## 用户原话

> 任务流程展示完全乱了，这句话竟然跑到开头去了，而且是错的，目前我只看到了1页幻灯片。而且你看我给你的图二，这几句话有重复的。修复任务流程，目前根本没法正常跑通全流程

> 你刚刚给我改错了，我的任务流程是langgraph架构，那个orchestrator.py，其实可以删掉了，他是之前sdd开发出来的吧，你确认下，我只想保证langgraph能跑通任务流程就可以了

**触发时间**：2026-06-28 17:55

**当前阶段**：OUTLINE_GENERATED（大纲生成后）

**项目架构**：**LangGraph**（`.env` 中 `USE_LANGGRAPH=true`）

---

## 经验回查

- **是否已有相关经验**：是
- **相关经验**：
  - `Bugfix: Timeline 校验顺序与按页任务进度`（2026-06-28）
- **为什么仍然犯错**：
  1. 未明确 LangGraph 架构只用 Timeline 不用 Message 气泡的职责边界
  2. `_save_assistant_message` 是 M1/M2 旧架构遗留，LangGraph 迁移时未清理
  3. `checkpoint_refs` 和 `stage_progress` 是独立数据流，未明确约定哪些字段必须同时写入

---

## 问题分析

### 问题1：重复的提示消息（LangGraph 架构特有）

**现象**：用户看到多条内容相似的提示消息

**直接原因**：
1. `outline.py` 发送 2 个 timeline 事件：narration + presentation
2. `graph/nodes.py` 第201行调用 `_save_assistant_message`，又发送气泡消息
3. 前端同时显示 Timeline（2条）和 Message 气泡（1条），共 3 条相似消息

**根本原因**：LangGraph 架构应该只用 **Agent Timeline** 展示流程，不应该用 Message 气泡

### 问题2：Page Count 缺失

**直接原因**：`OutlineNode` 的 `stage_progress_patch` 中没有 `page_count`

**根本原因**：`checkpoint_refs` 和 `stage_progress` 是独立数据流，不会自动同步

---

## 修复方案

### 修复1：移除 LangGraph 的 Message 气泡（核心修复）

**修改文件**：`backend/src/workflow/graph/nodes.py`

**修改说明**：移除 `executor_outline_node` 中的 `_save_assistant_message` 调用

### 修复2：同步 page_count 到 stage_progress

**修改文件**：`backend/src/workflow/nodes/pipeline_nodes.py`

**修改说明**：`stage_progress_patch` 中添加 `"page_count": slide_count`

---

## 修改文件清单

1. ✅ `backend/src/workflow/graph/nodes.py` — 移除 `_save_assistant_message`
2. ✅ `backend/src/workflow/nodes/pipeline_nodes.py` — 添加 `page_count` 到 `stage_progress_patch`
3. ✅ `backend/src/services/pipeline/outline.py` — 保持 timeline 事件不变
4. ✅ `backend/src/workflow/orchestrator.py` — 保持旧架构兼容（`if not langgraph_enabled()`）

---

## 验证方式

1. 确认 `.env` 中 `USE_LANGGRAPH=true`
2. 创建新任务 → 等待 `OUTLINE_GENERATED`
3. 检查：
   - Timeline 中只有 narration + presentation（共2个）
   - **没有** message 气泡显示"已为您生成 X 页大纲"
   - Plan 展开为 "3个宏观步骤 + N个页面步骤"

---

## 关键规则

### LangGraph 架构职责边界

- ✅ 使用 **Agent Timeline** 展示所有流程事件
- ❌ 不使用 **Message 气泡**展示流程消息（只在 Clarification 阶段使用）
- `executor_*_node` 只调用 pipeline 函数，不调用 `_save_assistant_message`

### Stage Progress vs Checkpoint

- `stage_progress`：前端实时查询（通过 snapshot 返回）
- `checkpoint_refs`：后端审计和持久化
- **关键数据必须同时写入两处**（page_count、total_slides 等）
