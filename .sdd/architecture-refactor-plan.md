# 架构重构方案：LangGraph 接管完整流程

> 2026-06-28 · 用户需求：清理 orchestrator + WorkflowNode 混乱架构，LangGraph 接管完整业务流程

---

## 当前架构问题

### 双重状态机

```text
❌ 当前：
API → orchestrator.schedule_advance()
    → find_runnable_node(task.stage)  # 根据 task.stage 找 WorkflowNode
      → ResearchNode.run()
        → run_executor_research_if_enabled()
          → graph.ainvoke()  # LangGraph 只处理部分逻辑
```

**问题**：
1. **WorkflowNode 是无意义的包装层**：ResearchNode/OutlineNode 只是转发给 LangGraph
2. **ThemeNode/SlideDeckNode 还没迁移**：仍在用旧的 pipeline 逻辑
3. **`if langgraph_enabled()` 到处都是**：代码分支混乱，维护成本高
4. **task.stage 和 graph.state 双状态**：需要手动同步，容易不一致

---

## 目标架构

### 清晰的单向流

```text
✅ 目标：
API → workflow_service.start_workflow(task_id)
    → graph.astream(initial_state)  # LangGraph 负责完整流程
      → coordinator → planner → executor → verifier
      
workflow_service 只监听 graph 输出：
  - 写 workflow_events（SSE 展示）
  - 同步 task.status/stage
  - 处理 interrupt（pause/resume/confirm）
```

---

## 详细重构方案

### Phase 1: 扩展 LangGraph graph（完整流程）

**目标**：LangGraph 接管从 Coordinator 到 Slides 的全流程

#### 1.1 新增 LangGraph 节点

```python
# src/workflow/graph/nodes.py

async def executor_theme_node(state: TaskGraphState) -> TaskGraphState:
    """Executor — 生成主题与样页"""
    task_id = state["task_id"]
    # 调用 theme pipeline
    from src.services.pipeline.theme import generate_deck_theme, generate_sample_slide
    # 返回 state update
    return {
        **state,
        "executor_theme_done": True,
        "awaiting_theme_confirm": True,  # 触发 interrupt
    }

async def executor_slides_node(state: TaskGraphState) -> TaskGraphState:
    """Executor — 批量生成幻灯片"""
    task_id = state["task_id"]
    # 调用 slide pipeline
    from src.services.slide_service import generate_slides_batch
    # 返回 state update
    return {
        **state,
        "executor_slides_done": True,
        "total_slides": len(slides),
    }

async def verifier_slides_node(state: TaskGraphState) -> TaskGraphState:
    """Verifier — 校验幻灯片"""
    # 校验逻辑
    return {
        **state,
        "verify_slides_passed": True/False,
        "failed_slides": [...],
    }
```

#### 1.2 扩展 graph 拓扑

```python
# src/workflow/graph/graph.py

def build_full_workflow_graph() -> Any:
    """完整的 C→P→E→V graph：从澄清到幻灯片生成"""
    graph = StateGraph(TaskGraphState)
    
    # 节点注册
    graph.add_node("coordinator", coordinator_node)
    graph.add_node("planner", planner_node)
    graph.add_node("executor_research", executor_research_node)
    graph.add_node("verifier_research", verifier_research_node)
    graph.add_node("executor_outline", executor_outline_node)
    graph.add_node("verifier_outline", verifier_outline_node)
    graph.add_node("executor_theme", executor_theme_node)  # 新增
    graph.add_node("executor_slides", executor_slides_node)  # 新增
    graph.add_node("verifier_slides", verifier_slides_node)  # 新增
    graph.add_node("planner_repair", planner_repair_node)
    
    # 边定义
    graph.add_edge(START, "coordinator")
    graph.add_conditional_edges("coordinator", route_after_coordinator)
    # ... research → outline 
    graph.add_edge("verifier_outline", "executor_theme")  # outline → theme
    graph.add_edge("executor_theme", "executor_slides")  # theme → slides
    graph.add_edge("executor_slides", "verifier_slides")
    graph.add_conditional_edges("verifier_slides", route_after_verifier_slides)
    
    # interrupt_before 定义门控点
    return graph.compile(
        checkpointer=MemorySaver(),
        interrupt_before=[
            "planner",  # 澄清后 interrupt
            "executor_outline",  # research 后 interrupt（可选）
            "executor_theme",  # outline 确认后 interrupt
            "executor_slides",  # theme 确认后 interrupt
        ]
    )
```

#### 1.3 状态同步规则

```python
# src/workflow/graph/state.py

class TaskGraphState(TypedDict, total=False):
    # 基础
    task_id: str
    user_message: str
    
    # Coordinator
    need_clarification: bool
    awaiting_user: bool
    clarification_form: dict | None
    
    # Planner
    plan_id: str
    planner_done: bool
    
    # Executor
    executor_research_done: bool
    executor_outline_done: bool
    executor_theme_done: bool
    executor_slides_done: bool
    
    # Verifier
    verify_research_passed: bool
    verify_outline_passed: bool
    verify_slides_passed: bool
    
    # 门控状态
    awaiting_outline_confirm: bool
    awaiting_theme_confirm: bool
    
    # 业务数据
    outline_page_count: int
    theme_sample_index: int | None
    total_slides: int
    failed_slides: list[int]
    
    # 元数据
    metadata: dict
```

---

### Phase 2: 简化 workflow_service（原 orchestrator）

**目标**：orchestrator 变成纯粹的运行时控制器，不再负责业务调度

#### 2.1 重命名与职责

```python
# 重命名文件
src/workflow/orchestrator.py 
  → src/workflow/workflow_service.py
```

#### 2.2 新的核心函数

```python
# src/workflow/workflow_service.py

async def start_workflow(
    task_id: str,
    *,
    user_message: str = "",
    resume_from_interrupt: bool = False,
) -> None:
    """启动 LangGraph workflow，监听输出，同步状态"""
    
    # 1. 加载任务上下文
    async with async_session_maker() as session:
        task = await session.get(Task, task_id)
        if not task:
            return
        
        # 2. 获取 lease
        owner = f"workflow-{uuid.uuid4().hex[:8]}"
        acquired = await acquire_lease(session, task_id, owner, ttl=600)
        if not acquired:
            return
    
    try:
        # 3. 初始化 LangGraph state
        config = {"configurable": {"thread_id": task_id}}
        graph = get_full_workflow_graph()
        
        if resume_from_interrupt:
            # 从 interrupt 恢复
            current = await graph.aget_state(config)
            # update_state: 清除 awaiting_user 等标志
            await graph.aupdate_state(config, {"awaiting_user": False})
        else:
            # 首次启动
            initial_state: TaskGraphState = {
                "task_id": task_id,
                "user_message": user_message,
            }
        
        # 4. 流式执行 graph
        async for chunk in graph.astream(
            initial_state if not resume_from_interrupt else None,
            config=config,
            stream_mode="updates",
        ):
            # 5. 处理每个 node 的输出
            for node_name, node_output in chunk.items():
                await _handle_node_output(task_id, node_name, node_output)
        
        # 6. 检查是否 interrupt
        final_state = await graph.aget_state(config)
        if final_state.next:  # 有 next 节点 = interrupt
            # 写入等待状态
            async with async_session_maker() as session:
                await _mark_task_waiting_confirm(session, task_id, final_state)
        else:
            # 完成
            async with async_session_maker() as session:
                await transition_task(session, task_id, TaskStage.DONE)
    
    finally:
        async with async_session_maker() as session:
            await release_lease(session, task_id, owner)


async def _handle_node_output(
    task_id: str,
    node_name: str,
    node_output: dict,
) -> None:
    """处理 LangGraph node 输出：写 events + 同步 task 状态"""
    async with async_session_maker() as session:
        # 根据 node_name 映射到 task.stage
        stage_map = {
            "coordinator": TaskStage.INTENT_PARSED,
            "planner": TaskStage.RESEARCH_PLANNED,
            "executor_research": TaskStage.EVIDENCE_READY,
            "executor_outline": TaskStage.OUTLINE_GENERATED,
            "executor_theme": TaskStage.THEME_DRAFTED,
            "executor_slides": TaskStage.CONTENT_GENERATING,
            "verifier_slides": TaskStage.VERIFYING,
        }
        
        if node_name in stage_map:
            await transition_task(session, task_id, stage_map[node_name])
        
        # 写 workflow_events（SSE 展示用）
        # node_output 中的 agent events 已经在 node 内部 emit 了
        # 这里只需要同步 stage progress
        if node_output.get("outline_page_count"):
            await session.execute(
                update(Task)
                .where(Task.id == task_id)
                .values(page_count=node_output["outline_page_count"])
            )
```

#### 2.3 Interrupt 处理（门控管理）

```python
# src/workflow/workflow_service.py

async def confirm_outline_and_continue(session: AsyncSession, task_id: str) -> None:
    """大纲确认后继续 graph"""
    # 1. 更新 task.outline_version（业务状态）
    await transition_task(session, task_id, TaskStage.OUTLINE_CONFIRMED, bump_outline_version=True)
    
    # 2. 更新 LangGraph state
    config = {"configurable": {"thread_id": task_id}}
    graph = get_full_workflow_graph()
    await graph.aupdate_state(config, {
        "awaiting_outline_confirm": False,
        "awaiting_user": False,
    }, as_node="executor_outline")
    
    # 3. 继续执行（会进入 executor_theme）
    asyncio.create_task(start_workflow(task_id, resume_from_interrupt=True))


async def confirm_theme_and_continue(session: AsyncSession, task_id: str) -> None:
    """主题确认后继续 graph"""
    await transition_task(session, task_id, TaskStage.STYLE_CONFIRMED, bump_theme_version=True)
    
    config = {"configurable": {"thread_id": task_id}}
    graph = get_full_workflow_graph()
    await graph.aupdate_state(config, {
        "awaiting_theme_confirm": False,
        "awaiting_user": False,
    }, as_node="executor_theme")
    
    asyncio.create_task(start_workflow(task_id, resume_from_interrupt=True))
```

#### 2.4 Pause/Resume/Cancel

```python
# src/workflow/workflow_service.py

async def pause_task(session: AsyncSession, task_id: str) -> bool:
    """暂停任务：中断 graph 执行"""
    # 1. 设置取消标志（graph 内部会检查）
    _cancel_tokens[task_id] = asyncio.Event()
    _cancel_tokens[task_id].set()
    
    # 2. 更新 task 状态
    task = await session.get(Task, task_id)
    config = {"configurable": {"thread_id": task_id}}
    graph = get_full_workflow_graph()
    state = await graph.aget_state(config)
    
    await session.execute(
        update(Task)
        .where(Task.id == task_id)
        .values(
            paused=True,
            stage_progress={"resume_stage": task.current_stage},
        )
    )
    return True


async def resume_task(session: AsyncSession, task_id: str) -> bool:
    """恢复任务：从 checkpoint 继续 graph"""
    task = await session.get(Task, task_id)
    if not task or not task.paused:
        return False
    
    await session.execute(
        update(Task).where(Task.id == task_id).values(paused=False)
    )
    
    # 从 interrupt 恢复
    asyncio.create_task(start_workflow(task_id, resume_from_interrupt=True))
    return True


async def retry_failed_stage(session: AsyncSession, task_id: str) -> tuple[bool, str]:
    """重试失败阶段：重置 graph state"""
    config = {"configurable": {"thread_id": task_id}}
    graph = get_full_workflow_graph()
    state = await graph.aget_state(config)
    
    # 重置失败标志
    await graph.aupdate_state(config, {
        "verify_research_passed": True,
        "verify_outline_passed": True,
        "verify_slides_passed": True,
        "metadata": {**state.values.get("metadata", {}), "retry_count": 0},
    })
    
    # 恢复到上一个可执行节点
    asyncio.create_task(start_workflow(task_id, resume_from_interrupt=True))
    return True, "已重置并恢复执行"
```

---

### Phase 3: 删除旧代码

#### 3.1 删除 WorkflowNode 体系

```bash
# 删除文件
rm src/workflow/nodes/pipeline_nodes.py
rm src/workflow/nodes/slides.py
rm src/workflow/nodes/agent.py
rm src/workflow/nodes/registry.py
# 保留 base.py 中的 RetryPolicy（如果 graph 需要）
```

#### 3.2 删除 if langgraph_enabled() 分支

```python
# 删除文件
rm src/workflow/graph/integration.py

# 清理调用处
# src/services/confirmation_service.py
- from src.workflow.graph.integration import langgraph_enabled
- if langgraph_enabled():
-     await resume_coordinator_planner_if_enabled(task_id)
+ # 直接调用 workflow_service
+ await confirm_outline_and_continue(session, task_id)
```

---

### Phase 4: API 层调整

#### 4.1 更新 API 调用

```python
# src/api/routers/tasks.py

@router.post("/{task_id}/confirm-outline")
async def confirm_outline_route(task_id: str, session: AsyncSession = Depends(get_session)):
-   from src.services.confirmation_service import confirm_outline
-   success = await confirm_outline(session, task_id, pages)
+   from src.workflow.workflow_service import confirm_outline_and_continue
+   success = await confirm_outline_and_continue(session, task_id)
    return {"success": success}

@router.post("/{task_id}/messages")
async def send_message_route(task_id: str, req: SendMessageRequest):
-   from src.workflow.orchestrator import schedule_advance
-   schedule_advance(task_id, user_message=req.content)
+   from src.workflow.workflow_service import start_workflow
+   asyncio.create_task(start_workflow(task_id, user_message=req.content))
```

---

## 最小可运行改动（分阶段实施）

### 阶段 1：扩展 LangGraph（不破坏现有流程）

**目标**：让 LangGraph graph 包含完整流程，但暂时保留 WorkflowNode 包装

1. ✅ 新增 `executor_theme_node`, `executor_slides_node`, `verifier_slides_node`
2. ✅ 扩展 `build_full_workflow_graph()` 拓扑
3. ✅ 添加 interrupt_before: `["executor_theme", "executor_slides"]`
4. ✅ 测试：确保 graph 能从 coordinator 跑到 slides

**验证**：
```python
# 手动测试
config = {"configurable": {"thread_id": "test-task-id"}}
graph = build_full_workflow_graph()
async for chunk in graph.astream({"task_id": "test-task-id", "user_message": "做个PPT"}, config):
    print(chunk)
```

### 阶段 2：workflow_service 接管启动（共存模式）

**目标**：新增 `workflow_service.start_workflow()`，与 orchestrator 共存

1. ✅ 创建 `src/workflow/workflow_service.py`
2. ✅ 实现 `start_workflow()`, `_handle_node_output()`
3. ✅ 实现 `confirm_outline_and_continue()`, `confirm_theme_and_continue()`
4. ✅ 在 `confirmation_service.py` 中添加 `USE_NEW_WORKFLOW_SERVICE` 开关

**验证**：
```python
# .env 中添加
USE_NEW_WORKFLOW_SERVICE=true

# 确认大纲后应该能继续到 theme
```

### 阶段 3：切换主路径 + 删除旧代码

**目标**：移除 orchestrator 的业务调度逻辑，只保留运行时控制

1. ✅ 删除 `USE_LANGGRAPH` 开关和所有 `if langgraph_enabled()` 分支
2. ✅ 删除 `WorkflowNode` registry 和所有 Node 类
3. ✅ 删除 `orchestrator.py` 中的 `find_runnable_node`, `execute_workflow_node`
4. ✅ 保留 `pause_task`, `resume_task`, `cancel_task`, `retry_failed_stage`（迁移到 workflow_service）
5. ✅ 删除 `orchestrator.py` 或重命名为 `workflow_legacy.py`（仅保留兼容性）

**验证**：
- 创建新任务 → 澄清 → 研究 → 大纲 → 确认大纲 → 主题 → 确认主题 → 幻灯片 → 完成
- Pause → Resume 能正常工作
- Retry 能正常工作

---

## 数据流对比

### 当前（混乱）

```text
用户输入
  ↓
API Router
  ↓
orchestrator.schedule_advance()
  ↓
find_runnable_node(task.stage)  ← task.stage 驱动
  ↓
ResearchNode.run()
  ↓
run_executor_research_if_enabled()
  ↓
graph.ainvoke()  ← LangGraph state 驱动
  ↓
手动同步 task.stage ← NodeOutput.target_stage
```

### 目标（清晰）

```text
用户输入
  ↓
API Router
  ↓
workflow_service.start_workflow(task_id)
  ↓
graph.astream(initial_state)  ← 只有 LangGraph state 驱动
  ↓
_handle_node_output():
  - 写 workflow_events（SSE 展示）
  - 同步 task.status/stage（前端展示）
  - 处理 interrupt（门控）
```

---

## 关键原则总结

1. ✅ **LangGraph 负责完整业务流程**：Coordinator → Planner → Executor(全阶段) → Verifier
2. ✅ **workflow_service 负责运行时控制**：启动、监听、事件、状态同步、pause/resume/cancel/retry
3. ✅ **task.status/stage 只是外部展示状态**：从 graph.state 同步而来，不反向驱动 graph
4. ✅ **workflow_events 只是展示事件流**：不是业务状态源
5. ✅ **删除所有 USE_LANGGRAPH 分支**：只有一条路径
6. ✅ **删除 WorkflowNode 包装层**：LangGraph node 直接调用 pipeline 函数

---

## 风险与注意事项

### 高风险

1. **checkpoint 持久化**：当前用 `MemorySaver`（内存），重启后丢失
   - 建议：迁移到 `SqliteSaver`（LangGraph checkpoint API）
2. **并发控制**：多个请求同时操作同一 task_id
   - 保留 lease 机制
3. **长时间运行**：graph 执行时间可能很长（联网检索、LLM 调用）
   - 保留 timeout 和 cancel 机制

### 中等风险

1. **前端兼容性**：task.status/stage 映射可能需要调整
   - 建议：保持 `TaskStage` enum 不变，只改后端实现
2. **SSE 事件格式**：workflow_events 的 type/payload 需要对齐
   - 已经对齐 agent.* 事件，应该无问题

### 低风险

1. **测试覆盖**：需要补充 graph 集成测试
2. **日志排查**：graph 内部日志需要完善

---

## 实施时间估算

| 阶段 | 工作量 | 风险 |
|-----|-------|------|
| 阶段1：扩展 LangGraph | 2-3天 | 低（可回滚）|
| 阶段2：workflow_service | 2-3天 | 中（共存模式）|
| 阶段3：删除旧代码 | 1-2天 | 高（不可回滚）|
| 测试与修复 | 2-3天 | 中 |
| **总计** | **7-11天** | |

---

## 后续优化方向

1. **SqliteSaver checkpoint**：持久化 graph state
2. **streaming events**：graph 内部直接 stream agent.* events
3. **动态 interrupt**：根据 brief 决定是否需要 theme 确认
4. **repair 策略**：verifier 失败后的修复逻辑
5. **监控与告警**：graph 执行时间、失败率、重试次数

---

## Phase 1 实施记录（2026-06-28）

**已完成**：
- `TaskGraphState` 扩展：`executor_theme_done`、`executor_slides_done`、`verify_slides_passed`、`outline_page_count`、`total_slides`
- 新增节点：`executor_theme_node`、`executor_slides_node`、`verifier_slides_node`
- Graph 拓扑扩展：`verifier_outline` → `executor_theme` → `executor_slides` → `verifier_slides` → END
- Interrupt 点：`planner`、`executor_outline`、`executor_theme`、`executor_slides`
- Runner：`run_executor_theme_graph`、`run_executor_slides_graph`
- Integration：`run_executor_theme_if_enabled`、`run_executor_slides_if_enabled`
- WorkflowNode 适配：`ThemeNode`、`SlideDeckNode` 委托 LangGraph 段执行
- 测试：`tests/test_langgraph_theme_slides.py`（20 个 LangGraph 相关测试通过）

**当前链路（共存模式）**：
```text
确认大纲 → schedule_advance → ThemeNode → run_executor_theme_graph
确认主题 → start_slide_generation → SlideDeckNode → run_executor_slides_graph
```

**下一阶段（Phase 2）**：新建 `workflow_service.py`，用 `graph.astream` 统一启动/监听，逐步替换 `schedule_advance` 循环。

---

## Phase 2 实施记录（2026-06-28）

**已完成**：
- 新增 `backend/src/workflow/workflow_service.py`
  - `schedule_workflow` / `advance_workflow`：LangGraph 主驱动
  - `run_stage_graph_segment`：按 `task.stage` 调用 research / outline / theme / slides 图段
  - `stream_graph_until_interrupt` + `handle_node_output`：astream 监听并同步 `task.stage`
  - 门控：`should_stop_at_gate` + outline/theme `confirmation.required` 事件
- `orchestrator.schedule_advance`：当 `USE_LANGGRAPH=true` 时委托 `workflow_service.schedule_workflow`
- 早期阶段（INIT / INTENT_PARSED / CLARIFYING）仍走 `orchestrator.advance_once`（ParseBrief / Clarify）
- 测试：`tests/test_workflow_service.py`（31 项相关测试通过）

**当前链路（LangGraph 主路径）**：
```text
schedule_advance → workflow_service.advance_workflow
  → 早期门控：advance_once（ParseBrief / Clarify）
  → 图段：REQUIREMENT_CONFIRMED→research→EVIDENCE_READY→outline→…→theme→slides
  → 门控暂停：awaiting_outline_confirm / awaiting_theme_confirm
```

**下一阶段（Phase 3）**：删除 WorkflowNode 包装层、`USE_LANGGRAPH=false` 分支；`orchestrator` 仅保留 pause/resume/cancel/retry API。

---

## Phase 3 实施记录（2026-06-28）

**已完成**：
- `nodes/registry.py` 仅保留：`ParseBriefNode`、`ClarifyNode`、`SlideRegenNode`
- 删除 `ResearchNode`、`OutlineNode`、`ThemeNode`、`SlideDeckNode` 类
- `graph/integration.py`：`langgraph_enabled()` 恒为 `True`（`USE_LANGGRAPH=false` 仅打废弃警告）
- `orchestrator.schedule_advance` 无条件委托 `workflow_service.schedule_workflow`
- `_commit_node_output` 移除 outline/theme 确认事件（由 `workflow_service` 负责）
- `confirmation_service._emit_post_clarify_narration` 恒为 no-op（planner 节点已发旁白）
- `config.use_langgraph` 默认 `True`；`.env.example` 标注废弃 false 分支

**当前链路**：
```text
API → schedule_advance → workflow_service.advance_workflow
  → 早期门控：advance_once（ParseBrief / Clarify）
  → LangGraph 图段：research → outline → theme → slides
  → 门控：awaiting_outline_confirm / awaiting_theme_confirm
  → 单页重生成：advance_once（SlideRegenNode / EDITING）

orchestrator 保留：pause / resume / cancel / retry / get_task_snapshot / advance_once
```
