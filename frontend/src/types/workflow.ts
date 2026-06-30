import type { TaskStage } from './taskStages.generated'

export interface ArtifactRef {
  artifact_id: string
  artifact_type: string
  version: number
  slide_index?: number | null
}

/** Authoritative snapshot from GET /snapshot or SSE task.snapshot */
export interface TaskSnapshotData {
  task_id: string
  status: string
  current_stage: string
  ui_step: number
  progress: number
  stage_progress: Record<string, unknown>
  brief_version: number
  outline_version: number
  theme_version: number
  deck_version: number
  active_run_id: string | null
  revision: number
  retry_count: number
  cancel_requested: boolean
  research_skipped: boolean
  last_error: Record<string, unknown> | null
  artifacts: ArtifactRef[]
  created_at: string
  updated_at: string
}

export type WorkflowEventType =
  | 'stage.started'
  | 'stage.progress'
  | 'stage.completed'
  | 'stage.failed'
  | 'tool.started'
  | 'tool.completed'
  | 'clarify.trace'
  | 'clarify.error'
  | 'artifact.created'
  | 'confirmation.required'
  | 'task.paused'
  | 'task.resumed'
  | 'task.cancelled'
  | 'agent.narration'
  | 'agent.plan'
  | 'agent.plan.step'
  | 'agent.search'
  | 'agent.read'
  | 'agent.summary'
  | 'agent.presentation'
  | 'agent.verify.issue'

export interface AgentEvent {
  eventId: string
  taskId: string
  runId: string | null
  sequence: number
  stage: string
  type: WorkflowEventType | string
  label: string
  progress: number | null
  publicPayload: Record<string, unknown>
  createdAt: string
}

export interface TaskEventsData {
  items: AgentEvent[]
  lastSequence: number
}

export type ConfirmationKind = 'clarification' | 'outline' | 'theme' | null

export type PageStatus =
  | 'waiting'
  | 'planning'
  | 'writing'
  | 'asset'
  | 'rendering'
  | 'verifying'
  | 'ready'
  | 'failed'

export interface ConfirmActionData {
  ok: boolean
  taskId: string
  currentStage: string
  idempotent?: boolean
  message?: string
}

export interface ClarificationOption {
  optionId: string
  label: string
  description?: string
  value?: unknown
}

export interface RequirementSummaryItem {
  field: string
  label: string
  value: string
  isDefault?: boolean
}

export type BriefFieldSource = 'user' | 'inferred' | 'default' | 'missing'

export interface BriefSummaryFieldValue {
  value: string | number
  source: BriefFieldSource
}

export interface BriefSummaryData {
  topic: BriefSummaryFieldValue
  purpose: BriefSummaryFieldValue
  audience: BriefSummaryFieldValue
  slideCount: BriefSummaryFieldValue
  style: BriefSummaryFieldValue
  contentSource: BriefSummaryFieldValue
  language: BriefSummaryFieldValue
}

export interface ClarificationTraceEvent {
  title: string
  detail: string
  status: 'done' | 'active' | 'pending'
}

export interface DefaultSettingItem {
  field: string
  label: string
  value: string
}

export interface ClarificationQuestion {
  questionId: string
  field: string
  question: string
  groupTitle?: string
  type: string
  options: string[]
  optionCards?: ClarificationOption[]
  defaultValue?: unknown
  reason?: string
  required?: boolean
  skippable?: boolean
  progressHint?: number
}

export interface ClarificationFormData {
  round: number
  maxRounds: number
  mode: string
  questions: ClarificationQuestion[]
  summary: RequirementSummaryItem[]
  mandatoryReasons?: string[]
  skipped: boolean
  introMessage?: string
  traceEvents?: ClarificationTraceEvent[]
  briefSummary?: BriefSummaryData | null
  priorityQuestions?: ClarificationQuestion[]
  defaultSettings?: DefaultSettingItem[]
  advancedFields?: RequirementSummaryItem[]
}

export interface ClarificationResponse {
  form: ClarificationFormData
  brief: Record<string, unknown> | null
}

export function parseStageValue(value: string): TaskStage {
  return value as TaskStage
}
