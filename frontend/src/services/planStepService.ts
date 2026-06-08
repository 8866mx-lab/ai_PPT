import api from './api'
import { mockGetPlanSteps } from '@/mocks'
import type { ApiResponse, PlanStepsData } from '@/types'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export async function getPlanSteps(taskId: string): Promise<ApiResponse<PlanStepsData>> {
  if (USE_MOCK) return mockGetPlanSteps(taskId)
  const res = await api.get<ApiResponse<PlanStepsData>>(`/tasks/${taskId}/plan-steps`)
  return res.data
}
