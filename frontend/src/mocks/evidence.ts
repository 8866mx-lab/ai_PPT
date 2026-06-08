import type { ApiResponse, EvidenceData } from '@/types'
import { findTask } from './tasks'
import { getRuntime } from './store'

/** GET /api/tasks/{task_id}/evidence */
export function mockGetEvidence(taskId: string): ApiResponse<EvidenceData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as EvidenceData }
  }
  const runtime = getRuntime(taskId)
  if (!runtime.evidence) {
    return {
      code: 200,
      message: 'success',
      data: { summary_points: [], sources: [] },
    }
  }
  return {
    code: 200,
    message: 'success',
    data: {
      summary_points: [...runtime.evidence.summary_points],
      sources: [...runtime.evidence.sources],
    },
  }
}
