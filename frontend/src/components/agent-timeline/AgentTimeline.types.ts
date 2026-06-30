import type { AgentEvent } from '@/types/workflow'
import type { EvidenceData } from '@/types'
import type { PlanStep } from '@/types/planStep'
import type { SlideListItem } from '@/types'
import type { TaskSnapshotData } from '@/types/workflow'
import type { PageStatus } from '@/types/workflow'

export type PlanStepStatus = 'pending' | 'running' | 'completed' | 'failed'

export interface AgentPlanStepView {
  stepId: string
  stepIndex: number
  name: string
  description?: string
  status: PlanStepStatus
}

export interface AgentPlanView {
  planId: string
  title: string
  steps: AgentPlanStepView[]
}

export type TimelineItemKind =
  | 'narration'
  | 'plan'
  | 'search'
  | 'read'
  | 'summary'
  | 'presentation'
  | 'verify'

export interface TimelineItemBase {
  id: string
  kind: TimelineItemKind
  sequence: number
  createdAt?: string
}

export interface NarrationTimelineItem extends TimelineItemBase {
  kind: 'narration'
  role: string
  text: string
}

export interface PlanTimelineItem extends TimelineItemBase {
  kind: 'plan'
  plan: AgentPlanView
}

export interface SearchTimelineItem extends TimelineItemBase {
  kind: 'search'
  query: string
  url?: string | null
}

export interface ReadTimelineItem extends TimelineItemBase {
  kind: 'read'
  url: string
  title: string
}

export interface SummaryTimelineItem extends TimelineItemBase {
  kind: 'summary'
  text: string
  viewRef?: string | null
}

export interface PresentationTimelineItem extends TimelineItemBase {
  kind: 'presentation'
  action: string
  detail: string
}

export interface VerifyTimelineItem extends TimelineItemBase {
  kind: 'verify'
  text: string
  slideIndex?: number | null
}

export type TimelineItem =
  | NarrationTimelineItem
  | PlanTimelineItem
  | SearchTimelineItem
  | ReadTimelineItem
  | SummaryTimelineItem
  | PresentationTimelineItem
  | VerifyTimelineItem

export interface AgentTimelineInput {
  workflowEvents: AgentEvent[]
  planSteps: PlanStep[]
  snapshot: TaskSnapshotData | null
  evidence: EvidenceData | null
  slides: SlideListItem[]
  pageStatuses: Record<number, PageStatus>
  currentStage: string
  streamMessage: string
}

export function mapLegacyStepStatus(status: string): PlanStepStatus {
  if (status === 'done') return 'completed'
  if (status === 'running') return 'running'
  if (status === 'failed') return 'failed'
  return 'pending'
}
