/**
 * AUTO-GENERATED from shared/task_stages.json — do not edit manually.
 * Run: python scripts/generate_task_stages_ts.py
 */

export const WORKFLOW_STAGES = ['INIT', 'INTENT_PARSED', 'CLARIFYING', 'REQUIREMENT_CONFIRMED', 'RESEARCH_PLANNED', 'RESEARCHING', 'EVIDENCE_READY', 'OUTLINE_GENERATED', 'OUTLINE_CONFIRMED', 'THEME_DRAFTED', 'STYLE_CONFIRMED', 'SLIDE_PLANNING', 'CONTENT_GENERATING', 'ASSET_GENERATING', 'HTML_RENDERING', 'VERIFYING', 'PREVIEW_READY', 'EDITING', 'EXPORTING', 'DONE'] as const
export const CONTROL_STAGES = ['PAUSED', 'CANCELLED', 'FAILED_RETRYABLE', 'FAILED_FINAL'] as const
export const TASK_STAGES = [...WORKFLOW_STAGES, ...CONTROL_STAGES] as const

export type TaskStage = (typeof TASK_STAGES)[number]

/** @deprecated Use TaskStage — kept for API backward compatibility */
export type TaskStatus = 'asset_matching' | 'awaiting_outline_confirm' | 'clarifying' | 'collecting' | 'completed' | 'created' | 'failed' | 'generating_html' | 'outlining' | 'planning' | 'regenerating' | 'slide_planning' | 'summarizing' | 'understanding' | 'verifying'

export const LEGACY_STATUS_TO_STAGE: Record<TaskStatus, TaskStage> = {'created': 'INIT', 'understanding': 'INTENT_PARSED', 'clarifying': 'CLARIFYING', 'planning': 'RESEARCH_PLANNED', 'collecting': 'RESEARCHING', 'summarizing': 'RESEARCHING', 'outlining': 'OUTLINE_GENERATED', 'awaiting_outline_confirm': 'OUTLINE_GENERATED', 'slide_planning': 'SLIDE_PLANNING', 'asset_matching': 'ASSET_GENERATING', 'generating_html': 'HTML_RENDERING', 'verifying': 'VERIFYING', 'completed': 'PREVIEW_READY', 'regenerating': 'EDITING', 'failed': 'FAILED_RETRYABLE'} as const

export const STAGE_TO_LEGACY_STATUS: Record<TaskStage, TaskStatus> = {'INIT': 'created', 'INTENT_PARSED': 'understanding', 'CLARIFYING': 'clarifying', 'REQUIREMENT_CONFIRMED': 'planning', 'RESEARCH_PLANNED': 'planning', 'RESEARCHING': 'collecting', 'EVIDENCE_READY': 'summarizing', 'OUTLINE_GENERATED': 'awaiting_outline_confirm', 'OUTLINE_CONFIRMED': 'awaiting_outline_confirm', 'THEME_DRAFTED': 'awaiting_outline_confirm', 'STYLE_CONFIRMED': 'slide_planning', 'SLIDE_PLANNING': 'slide_planning', 'CONTENT_GENERATING': 'slide_planning', 'ASSET_GENERATING': 'asset_matching', 'HTML_RENDERING': 'generating_html', 'VERIFYING': 'verifying', 'PREVIEW_READY': 'completed', 'EDITING': 'regenerating', 'EXPORTING': 'completed', 'DONE': 'completed', 'PAUSED': 'created', 'CANCELLED': 'failed', 'FAILED_RETRYABLE': 'failed', 'FAILED_FINAL': 'failed'} as const

export function parseTaskStage(value: string): TaskStage {
  if ((LEGACY_STATUS_TO_STAGE as Record<string, TaskStage>)[value]) {
    return (LEGACY_STATUS_TO_STAGE as Record<string, TaskStage>)[value]
  }
  if ((TASK_STAGES as readonly string[]).includes(value)) {
    return value as TaskStage
  }
  return 'INIT'
}

export function legacyStatusForStage(stage: TaskStage): TaskStatus {
  return STAGE_TO_LEGACY_STATUS[stage] ?? 'created'
}
