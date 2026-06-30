import api from './api'
import { mockGetTask } from '@/mocks'
import type { ApiResponse } from '@/types'
import type { TaskEventsData, TaskSnapshotData } from '@/types/workflow'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

interface SnapshotResponse {
  snapshot: TaskSnapshotData
}

export async function getTaskSnapshot(taskId: string): Promise<ApiResponse<SnapshotResponse>> {
  if (USE_MOCK) {
    const taskRes = await mockGetTask(taskId)
    if (taskRes.code !== 200 || !taskRes.data) {
      return { code: 404, message: 'not found', data: { snapshot: {} as TaskSnapshotData } }
    }
    const t = taskRes.data
    return {
      code: 200,
      message: 'ok',
      data: {
        snapshot: {
          task_id: t.id,
          status: t.status,
          current_stage: t.current_stage,
          ui_step: t.ui_step,
          progress: t.progress ?? 0,
          stage_progress: t.stage_progress ?? {},
          brief_version: t.brief_version ?? 0,
          outline_version: t.outline_version ?? 0,
          theme_version: t.theme_version ?? 0,
          deck_version: t.deck_version ?? 0,
          active_run_id: t.active_run_id ?? null,
          revision: t.revision ?? 1,
          retry_count: t.retry_count ?? 0,
          cancel_requested: t.cancel_requested ?? false,
          research_skipped: t.research_skipped ?? false,
          last_error: t.last_error ?? null,
          artifacts: [],
          created_at: t.created_at,
          updated_at: t.updated_at,
        },
      },
    }
  }
  const res = await api.get<ApiResponse<SnapshotResponse>>(`/tasks/${taskId}/snapshot`)
  return res.data
}

export async function getTaskEvents(
  taskId: string,
  afterSequence = 0
): Promise<ApiResponse<TaskEventsData>> {
  if (USE_MOCK) {
    return { code: 200, message: 'ok', data: { items: [], lastSequence: afterSequence } }
  }
  const res = await api.get<ApiResponse<TaskEventsData>>(`/tasks/${taskId}/events`, {
    params: { after_sequence: afterSequence },
  })
  return res.data
}
