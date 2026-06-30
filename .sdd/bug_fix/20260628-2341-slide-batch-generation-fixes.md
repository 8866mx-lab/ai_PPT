# Bug 修复报告：批量slide生成中断 + 校验卡片位置错误

## 用户报告

> 第一，在生成完第二页后，就没有继续生成第三页，任务流程还是不通畅。
> 第二个问题，这个第一页没通过校验的提示卡片，位置不对吧，按照任务流程，这一步应该是在大纲确认之后，所以应该展现在最后的位置吧

## 问题分析

### 问题1：生成完第二页后停止

**症状**：批量slide生成只完成2页就停止，没有继续生成剩余页面

**根因排查**：
1. `_generate_slides_inner`循环逻辑正常，但缺少详细日志追踪
2. 异常处理过于简单，单页失败时错误信息不明确
3. Recovery机制未覆盖`VERIFYING`阶段的中断

**影响范围**：
- 任何批量slide生成流程
- 中断后无法自动恢复

### 问题2：校验失败提示卡片位置不对

**症状**：slide校验失败的提示卡片显示在timeline早期阶段，而不是大纲确认之后

**根因**：
- `emit_agent_verify_issue`调用时传入`stage=TaskStage.VERIFYING.value`
- 导致事件插入到VERIFYING阶段的timeline位置
- 实际应该插入到PREVIEW_READY或DONE阶段

## 修复方案

### 修复1：增强批量生成日志与错误恢复

#### slide_service.py (L745-L767)

**改进点**：
- 增加详细的开始/完成日志
- 单页失败时明确提示"继续生成后续页面"
- 添加exc_info=True输出完整堆栈信息
- 批量结束后输出完整统计

```python
# 每页生成开始前记录
logger.info("Starting slide generation", task_id=task_id, index=idx, total=total)

# 失败时提示继续而非放弃
{"code": 500, "message": f"第 {idx} 页生成失败，继续生成后续页面"}

# 批量结束后统计
logger.info(
    "Batch slide generation finished",
    task_id=task_id,
    generated_this_run=generated_this_run,
    total_completed=len(completed) + generated_this_run,
    total_expected=total,
    failed=failed_indices,
)
```

#### recovery.py (L110-L150)

**改进点**：
- 增加`TaskStage.VERIFYING`到恢复范围
- recovery日志增加当前stage信息

```python
batch_stuck_stmt = select(Task).where(
    Task.current_stage.in_([
        TaskStage.SLIDE_PLANNING.value,
        TaskStage.STYLE_CONFIRMED.value,
        TaskStage.CONTENT_GENERATING.value,
        TaskStage.ASSET_GENERATING.value,
        TaskStage.HTML_RENDERING.value,
        TaskStage.VERIFYING.value,  # 新增
    ]),
    ...
)
```

### 修复2：调整校验失败卡片stage

#### slide_service.py (L521-L532)

**修改**：
```python
# 原：stage=TaskStage.VERIFYING.value
# 新：stage=TaskStage.PREVIEW_READY.value

await emit_agent_verify_issue(
    task_id,
    text=issue_text,
    stage=TaskStage.PREVIEW_READY.value,  # 改为PREVIEW_READY
    slide_index=index,
)
```

**效果**：
- 校验失败提示卡片现在显示在大纲确认之后（批量生成阶段）
- timeline顺序更符合用户预期

### 修复3：增强完成信息

#### slide_service.py (L785-L815)

**改进**：
- 区分部分失败和全部成功的消息
- 失败时列出失败页码（最多5个）
- 统一返回结构包含success/failed/total

```python
# 部分失败
completion_msg = (
    f"批量生成完成：成功 {success_count} 页，失败 {len(failed_indices)} 页"
    f"（页码：{', '.join(map(str, failed_indices[:5]))}...）。"
    f"您可以在右侧查看预览，失败的页面可单独重试。"
)

# 全部成功
completion_msg = (
    f"已成功生成 {total} 页幻灯片！您可以在右侧查看预览和 HTML 代码。"
)
```

## 验证要点

1. **批量生成完整性**：
   - 创建8页大纲
   - 确认生成全部8页（不应在第2页停止）
   - 查看日志输出每页的开始/完成记录

2. **单页失败恢复**：
   - 模拟某页LLM调用失败（如断网）
   - 确认后续页面继续生成
   - 最终消息显示部分成功/失败统计

3. **校验失败卡片位置**：
   - 触发某页校验失败（如内容过短）
   - 检查timeline中"第X页校验未通过"卡片位置
   - 应显示在大纲确认之后，而非VERIFYING阶段

4. **Recovery测试**：
   - 批量生成到第3页时强制重启backend
   - 刷新页面，检查是否自动续跑第4-8页
   - 确认VERIFYING阶段的中断也能恢复

## 改进效果

### 日志可追踪性
- 每页生成开始/结束都有明确日志
- 失败时输出完整堆栈（exc_info=True）
- 批量结束时统计清晰

### 用户体验
- 单页失败不影响后续页面
- 校验失败提示位置符合预期
- 完成消息区分部分失败和全部成功

### 鲁棒性
- Recovery覆盖VERIFYING阶段
- 详细日志便于排查问题
- 错误处理更完善

## 相关文件

- `Projects_Repo/1/backend/src/services/slide_service.py`
- `Projects_Repo/1/backend/src/workflow/recovery.py`

## 关联修复

- [20260628-2130-stuck-after-one-slide.md](./20260628-2130-stuck-after-one-slide.md) - 生成1页后卡住（主题门控问题）

## 经验沉淀

### 批量异步任务设计原则

1. **独立性**：单个子任务失败不应中断整个批量流程
2. **可恢复性**：中断后能从断点续跑，不重复已完成的子任务
3. **可观测性**：每个子任务的开始/结束/失败都有明确日志
4. **明确反馈**：最终消息区分全部成功 vs 部分成功 vs 全部失败

### Timeline事件stage选择

- 事件stage决定其在timeline中的显示位置
- 选择stage时考虑用户心智模型：什么阶段看到这个事件最合理
- 验证事件应归属于结果阶段（PREVIEW_READY/DONE），而非中间过程（VERIFYING）

### Recovery机制完整性

- Recovery扫描需覆盖所有可能中断的stage
- 不仅检查起点和终点，中间执行阶段也可能中断
- 日志输出应包含当前stage，便于判断中断位置
