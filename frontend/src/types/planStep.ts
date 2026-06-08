import type { PlanStepStatus } from './task'

/** GET /api/tasks/{id}/plan-steps — item */
export interface PlanStep {
  id: string
  step_index: number
  name: string
  description: string
  status: PlanStepStatus
}

/** GET /api/tasks/{id}/plan-steps — response data */
export interface PlanStepsData {
  items: PlanStep[]
}
