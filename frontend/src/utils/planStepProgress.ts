import type { TaskStage } from '@/types'
import { parseTaskStage } from '@/types'
import type { AgentPlanView, PlanStepStatus } from '@/components/agent-timeline/AgentTimeline.types'

export interface PlanProgressCap {
  maxCompleted: number
  runningIndex: number | null
}

const MACRO_PREP_STEPS = 3

/** Max completed macro-plan steps allowed per workflow stage (defense against stale SSE). */
export function planProgressCapForStage(stage: TaskStage, pageCount = 0): PlanProgressCap {
  const slideStepStart = MACRO_PREP_STEPS + 1
  const totalSteps = pageCount > 0 ? MACRO_PREP_STEPS + pageCount : 6

  switch (stage) {
    case 'REQUIREMENT_CONFIRMED':
    case 'RESEARCH_PLANNED':
      return { maxCompleted: 0, runningIndex: 1 }
    case 'RESEARCHING':
      return { maxCompleted: 0, runningIndex: 1 }
    case 'EVIDENCE_READY':
      return { maxCompleted: 2, runningIndex: null }
    case 'OUTLINE_GENERATED':
    case 'OUTLINE_CONFIRMED':
      return { maxCompleted: MACRO_PREP_STEPS, runningIndex: null }
    case 'THEME_DRAFTED':
    case 'STYLE_CONFIRMED':
      return { maxCompleted: MACRO_PREP_STEPS, runningIndex: null }
    case 'SLIDE_PLANNING':
    case 'CONTENT_GENERATING':
    case 'ASSET_GENERATING':
    case 'HTML_RENDERING':
    case 'VERIFYING':
      return pageCount > 0
        ? { maxCompleted: MACRO_PREP_STEPS, runningIndex: slideStepStart }
        : { maxCompleted: MACRO_PREP_STEPS, runningIndex: slideStepStart }
    case 'PREVIEW_READY':
    case 'DONE':
    case 'EDITING':
      return { maxCompleted: totalSteps, runningIndex: null }
    default:
      return { maxCompleted: 0, runningIndex: null }
  }
}

export function normalizePlanByStage(
  plan: AgentPlanView,
  currentStage: string,
  pageCount = 0
): AgentPlanView {
  const stage = parseTaskStage(currentStage)
  if (stage === 'FAILED_RETRYABLE' || stage === 'FAILED_FINAL') {
    return plan
  }
  const { maxCompleted, runningIndex } = planProgressCapForStage(stage, pageCount)
  const steps = plan.steps.map((step) => {
    const idx = step.stepIndex
    let status: PlanStepStatus = step.status

    // Per-page steps keep live status from pageStatuses when already set.
    if (pageCount > 0 && idx > MACRO_PREP_STEPS) {
      if (status === 'completed' || status === 'failed' || status === 'running') {
        return step
      }
    }

    if (idx <= maxCompleted) {
      if (status !== 'failed') status = 'completed'
    } else if (runningIndex !== null && idx === runningIndex) {
      if (status === 'pending') status = 'running'
    } else if (status === 'completed' || status === 'running') {
      status = 'pending'
    }

    return status === step.status ? step : { ...step, status }
  })
  return { ...plan, steps }
}
