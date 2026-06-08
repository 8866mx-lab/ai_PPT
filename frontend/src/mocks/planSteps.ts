import type { ApiResponse, PlanStepsData } from '@/types'
import { findTask } from './tasks'
import { getRuntime } from './store'

/** GET /api/tasks/{task_id}/plan-steps */
export function mockGetPlanSteps(taskId: string): ApiResponse<PlanStepsData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as PlanStepsData }
  }
  const runtime = getRuntime(taskId)
  return {
    code: 200,
    message: 'success',
    data: { items: [...runtime.planSteps] },
  }
}
