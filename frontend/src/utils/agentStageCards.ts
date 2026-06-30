import type { TaskStage } from '@/types/taskStages.generated'
import { parseTaskStage } from '@/types'
import type { ConfirmationKind } from '@/types/workflow'

/** Agent pipeline cards shown in TaskStream (driven by snapshot.current_stage). */
export type AgentCardId =
  | 'understanding'
  | 'clarifying'
  | 'planning'
  | 'collecting'
  | 'summarizing'
  | 'outlining'

export type AgentCardState = 'pending' | 'running' | 'done'

export const AGENT_STAGE_CARDS: Array<{ id: AgentCardId; label: string }> = [
  { id: 'understanding', label: '理解' },
  { id: 'clarifying', label: '澄清' },
  { id: 'planning', label: '规划' },
  { id: 'collecting', label: '素材收集' },
  { id: 'summarizing', label: '证据归纳' },
  { id: 'outlining', label: '大纲' },
]

/** Monotonic workflow order — must align with backend TaskStage progression. */
const WORKFLOW_STAGE_ORDER: TaskStage[] = [
  'INIT',
  'INTENT_PARSED',
  'CLARIFYING',
  'REQUIREMENT_CONFIRMED',
  'RESEARCH_PLANNED',
  'RESEARCHING',
  'EVIDENCE_READY',
  'OUTLINE_GENERATED',
  'OUTLINE_CONFIRMED',
  'THEME_DRAFTED',
  'STYLE_CONFIRMED',
  'SLIDE_PLANNING',
  'CONTENT_GENERATING',
  'ASSET_GENERATING',
  'HTML_RENDERING',
  'VERIFYING',
  'PREVIEW_READY',
  'EDITING',
  'EXPORTING',
  'DONE',
]

const CARD_START_STAGE: Record<AgentCardId, TaskStage> = {
  understanding: 'INTENT_PARSED',
  clarifying: 'CLARIFYING',
  planning: 'REQUIREMENT_CONFIRMED',
  collecting: 'RESEARCHING',
  summarizing: 'EVIDENCE_READY',
  outlining: 'OUTLINE_GENERATED',
}

function stageOrderIndex(stage: TaskStage): number {
  const idx = WORKFLOW_STAGE_ORDER.indexOf(stage)
  if (idx >= 0) return idx
  if (stage === 'PAUSED' || stage === 'CANCELLED') return -1
  if (stage === 'FAILED_RETRYABLE' || stage === 'FAILED_FINAL') return -1
  return 0
}

function nextCardStartStage(cardId: AgentCardId): TaskStage {
  const cards = AGENT_STAGE_CARDS
  const idx = cards.findIndex((c) => c.id === cardId)
  if (idx < 0 || idx >= cards.length - 1) {
    return 'SLIDE_PLANNING'
  }
  return CARD_START_STAGE[cards[idx + 1].id]
}

/**
 * Derive agent stage card state from snapshot.current_stage (not legacy task.status).
 */
export function getAgentCardState(cardId: AgentCardId, currentStage: string): AgentCardState {
  const stage = parseTaskStage(currentStage)
  const currentIdx = stageOrderIndex(stage)

  if (currentIdx < 0) {
    return 'pending'
  }

  const slidePlanningIdx = stageOrderIndex('SLIDE_PLANNING')
  if (currentIdx >= slidePlanningIdx) {
    return 'done'
  }

  const startIdx = stageOrderIndex(CARD_START_STAGE[cardId])
  const endIdx = stageOrderIndex(nextCardStartStage(cardId))

  if (currentIdx < startIdx) return 'pending'
  if (currentIdx >= endIdx) return 'done'
  return 'running'
}

/** Show agent stage cards once the workflow has left INIT. */
export function shouldShowAgentStageCards(currentStage: string, hasMessages: boolean): boolean {
  const stage = parseTaskStage(currentStage)
  if (stage !== 'INIT') return true
  return hasMessages
}

export function isWorkflowStreamActive(currentStage: string): boolean {
  const stage = parseTaskStage(currentStage)
  return stage !== 'INIT' && stage !== 'DONE' && stage !== 'CANCELLED' && stage !== 'FAILED_FINAL'
}

/** Auto-scroll chat stream only while agent is streaming; pause at confirmation gates. */
export function shouldStickStreamToBottom(
  currentStage: string,
  confirmationKind: ConfirmationKind
): boolean {
  if (!isWorkflowStreamActive(currentStage)) return false
  if (confirmationKind === 'outline' || confirmationKind === 'clarification') {
    return false
  }
  return true
}

export function isTaskCompletedStage(currentStage: string): boolean {
  const stage = parseTaskStage(currentStage)
  return stage === 'DONE' || stage === 'PREVIEW_READY'
}

export function canRegenerateSlideFromChat(currentStage: string): boolean {
  const stage = parseTaskStage(currentStage)
  return stage === 'DONE' || stage === 'PREVIEW_READY' || stage === 'EDITING'
}

export function inputPlaceholderForStage(currentStage: string, isGenerating: boolean): string {
  if (isGenerating) return '生成中，请稍候…'
  const stage = parseTaskStage(currentStage)
  if (stage === 'OUTLINE_GENERATED') {
    return '可在此修改大纲要求，如「第 6 页改为国内框架对比」'
  }
  if (stage === 'DONE' || stage === 'PREVIEW_READY' || stage === 'EDITING') {
    return '描述一下需要在幻灯片中修改、添加或改进的内容…'
  }
  return '描述你的 PPT 主题、受众和页数要求…'
}
