import type { TaskStage } from '@/types/taskStages.generated'
import type { ConfirmationKind, TaskSnapshotData } from '@/types/workflow'
import { parseTaskStage } from '@/types'

export const WORKBENCH_STEPS = [
  { step: 1 as const, label: '理解需求' },
  { step: 2 as const, label: '整理内容' },
  { step: 3 as const, label: '生成大纲' },
  { step: 4 as const, label: '生成设计' },
  { step: 5 as const, label: '生成页面' },
  { step: 6 as const, label: '检查结果' },
]

const STAGE_TO_WORKBENCH_STEP: Record<string, number> = {
  INIT: 1,
  INTENT_PARSED: 1,
  CLARIFYING: 1,
  REQUIREMENT_CONFIRMED: 1,
  RESEARCH_PLANNED: 2,
  RESEARCHING: 2,
  EVIDENCE_READY: 2,
  OUTLINE_GENERATED: 3,
  OUTLINE_CONFIRMED: 3,
  THEME_DRAFTED: 4,
  STYLE_CONFIRMED: 4,
  SLIDE_PLANNING: 5,
  CONTENT_GENERATING: 5,
  ASSET_GENERATING: 5,
  HTML_RENDERING: 5,
  VERIFYING: 6,
  PREVIEW_READY: 6,
  EDITING: 6,
  EXPORTING: 6,
  DONE: 6,
  PAUSED: 0,
  CANCELLED: 0,
  FAILED_RETRYABLE: 0,
  FAILED_FINAL: 0,
}

const STAGE_TITLES: Record<string, string> = {
  INIT: '准备开始',
  INTENT_PARSED: '理解需求',
  CLARIFYING: '澄清需求',
  REQUIREMENT_CONFIRMED: '需求已确认',
  RESEARCH_PLANNED: '规划检索',
  RESEARCHING: '整理内容',
  EVIDENCE_READY: '证据已就绪',
  OUTLINE_GENERATED: '大纲待确认',
  OUTLINE_CONFIRMED: '大纲已确认',
  THEME_DRAFTED: '生成设计中',
  STYLE_CONFIRMED: '设计已确认',
  SLIDE_PLANNING: '规划页面',
  CONTENT_GENERATING: '撰写内容',
  ASSET_GENERATING: '匹配配图',
  HTML_RENDERING: '渲染页面',
  VERIFYING: '检查结果',
  PREVIEW_READY: '预览就绪',
  EDITING: '编辑中',
  EXPORTING: '导出中',
  DONE: '已完成',
  PAUSED: '已暂停',
  CANCELLED: '已取消',
  FAILED_RETRYABLE: '生成失败',
  FAILED_FINAL: '无法继续',
}

const GENERATING_STAGES = new Set<TaskStage>([
  'SLIDE_PLANNING',
  'CONTENT_GENERATING',
  'ASSET_GENERATING',
  'HTML_RENDERING',
])

export function workbenchStepFromStage(stage: string): number {
  return STAGE_TO_WORKBENCH_STEP[stage] ?? 1
}

export function stageTitle(stage: string): string {
  return STAGE_TITLES[stage] ?? stage
}

export function isGeneratingStage(stage: string): boolean {
  return GENERATING_STAGES.has(parseTaskStage(stage))
}

/** 智能体正在自动处理（无人工门禁）的所有阶段：研究、大纲生成、设计、逐页生成、校验。 */
const RUNNING_STAGES = new Set<TaskStage>([
  'INTENT_PARSED',
  'REQUIREMENT_CONFIRMED',
  'RESEARCH_PLANNED',
  'RESEARCHING',
  'EVIDENCE_READY',
  'OUTLINE_CONFIRMED',
  'THEME_DRAFTED',
  'STYLE_CONFIRMED',
  'SLIDE_PLANNING',
  'CONTENT_GENERATING',
  'ASSET_GENERATING',
  'HTML_RENDERING',
  'VERIFYING',
])

/**
 * 任务是否正处于「运行中」状态：智能体在自动推进、不等待用户输入。
 * 处于澄清 / 大纲确认等人工门禁时返回 false（用户需要交互）。
 */
export function isTaskRunningStage(
  stage: string,
  confirmationKind: ConfirmationKind
): boolean {
  if (confirmationKind) return false
  return RUNNING_STAGES.has(parseTaskStage(stage))
}

export function isSlideGenerationStage(stage: string): boolean {
  const s = parseTaskStage(stage)
  return (
    GENERATING_STAGES.has(s) ||
    s === 'VERIFYING' ||
    s === 'PREVIEW_READY' ||
    s === 'EDITING' ||
    s === 'DONE'
  )
}

/** 澄清/主题等门禁卡片（须随 snapshot 更新展示，位于 Timeline 之前）。 */
export function shouldShowGateControlCard(
  stage: string,
  confirmationKind: ConfirmationKind
): boolean {
  const s = parseTaskStage(stage)
  if (s === 'FAILED_RETRYABLE' || s === 'PAUSED' || s === 'FAILED_FINAL') return false
  return confirmationKind !== null && confirmationKind !== 'outline'
}

/** 失败/暂停控制卡片 — 按任务顺序排在 Timeline 之后。 */
export function shouldShowFailureControlCard(stage: string): boolean {
  const s = parseTaskStage(stage)
  return s === 'FAILED_RETRYABLE' || s === 'PAUSED'
}

/** @deprecated 使用 shouldShowGateControlCard / shouldShowFailureControlCard */
export function shouldShowControlCard(
  stage: string,
  confirmationKind: ConfirmationKind
): boolean {
  return (
    shouldShowFailureControlCard(stage) || shouldShowGateControlCard(stage, confirmationKind)
  )
}

export function confirmationKindFromSnapshot(snapshot: TaskSnapshotData | null): ConfirmationKind {
  if (!snapshot) return null
  const sp = snapshot.stage_progress ?? {}
  const stage = parseTaskStage(snapshot.current_stage)

  if (stage === 'CLARIFYING' && sp.awaiting_clarification) return 'clarification'
  if (stage === 'OUTLINE_GENERATED' && sp.awaiting_outline_confirm) return 'outline'
  if (stage === 'THEME_DRAFTED' && sp.awaiting_theme_confirm) return 'theme'
  return null
}

/** PRD §3.2.2：澄清卡提交后保留在中栏历史，只读展示。 */
export function shouldShowClarificationHistory(
  snapshot: TaskSnapshotData | null,
  confirmationKind: ConfirmationKind
): boolean {
  if (confirmationKind === 'clarification') return false
  if (!snapshot) return false
  const sp = snapshot.stage_progress ?? {}
  if (sp.clarification_submitted || sp.clarification_skipped) return true
  const stage = parseTaskStage(snapshot.current_stage)
  if (['INIT', 'INTENT_PARSED', 'CLARIFYING'].includes(stage)) return false
  return Boolean(sp.question_count)
}

export function workbenchStepState(
  step: number,
  currentStep: number,
  stage: string
): 'pending' | 'active' | 'done' {
  const s = parseTaskStage(stage)
  if (s === 'FAILED_RETRYABLE' || s === 'FAILED_FINAL' || s === 'CANCELLED') {
    return step === currentStep ? 'active' : step < currentStep ? 'done' : 'pending'
  }
  if (s === 'PAUSED') {
    return step <= currentStep ? (step === currentStep ? 'active' : 'done') : 'pending'
  }
  if (step < currentStep) return 'done'
  if (step === currentStep) return 'active'
  return 'pending'
}
