# Bug 修复报告：澄清默认文案误导 + 大纲不可见

## 用户原话

> 我批注了2个问题
> 1. 自动跳过/默认选择时提示词应明确表达，现在像用户自己选的
> 2. 确认大纲时看不到大纲

## 经验回查

- 有相关：M1 澄清 PRD（15s 自动提交、全部跳过）
- 重复犯错：历史卡 `answersFromBrief` 把默认值渲染成「已选中」高亮；大纲仅 `outlinePages.length>0` 才展示编辑器且 SSE 未刷新 outline

## 问题分析

### 问题 1
- **现象**：超时自动提交或「全部跳过」后，历史澄清卡仍显示 introMessage + 深色选中 pill
- **根因**：未区分 `clarification_submit_mode`；brief 默认值被当作用户选择展示

### 问题 2
- **现象**：出现「确认大纲」卡片但无大纲树
- **根因**：`showOutlineEditor` 要求 `outlinePages.length>0`；`awaiting_outline_confirm` 时未主动 `refreshWorkflowArtifacts`

## 修复

| 区域 | 修改 |
|------|------|
| 后端 | `submitMode` 字段；`skip_defaults` / `auto_timeout` 写入 `stage_progress` |
| `ClarificationHistory` | 按 mode 换标题/说明；默认路径用灰色 pill |
| `TaskStream` | 大纲待确认即展示区域；空态加载+重试 |
| `useWorkspaceStore` | snapshot/SSE 触发 outline 刷新 |

## 验证

- vitest 43 passed
- 手动：全部跳过 → 历史卡显示「已使用默认设置继续」；大纲阶段可见树或加载态
