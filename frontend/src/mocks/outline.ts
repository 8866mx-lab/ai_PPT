import type { ApiResponse, OutlineConfirmData, OutlineData, OutlinePage, OutlineUpdateData } from '@/types'
import { findTask, patchTask } from './tasks'
import { getRuntime } from './store'
import { startSlideGeneration } from './stream'

/** GET /api/tasks/{task_id}/outline */
export function mockGetOutline(taskId: string): ApiResponse<OutlineData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as OutlineData }
  }
  const runtime = getRuntime(taskId)
  return {
    code: 200,
    message: 'success',
    data: { pages: [...runtime.outlinePages] },
  }
}

/** PUT /api/tasks/{task_id}/outline */
export function mockUpdateOutline(
  taskId: string,
  pages: OutlinePage[]
): ApiResponse<OutlineUpdateData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as OutlineUpdateData }
  }
  const runtime = getRuntime(taskId)
  if (runtime.outlineConfirmed) {
    return { code: 409, message: '大纲已确认，不可编辑', data: null as unknown as OutlineUpdateData }
  }
  runtime.outlinePages = pages.map((p, i) => ({
    ...p,
    index: i + 1,
    sort_order: i + 1,
  }))
  return { code: 200, message: 'success', data: { updated: true } }
}

/** POST /api/tasks/{task_id}/outline/confirm */
export function mockConfirmOutline(taskId: string): ApiResponse<OutlineConfirmData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as OutlineConfirmData }
  }
  const runtime = getRuntime(taskId)
  if (runtime.outlinePages.length === 0) {
    return { code: 422, message: '大纲为空，无法确认', data: null as unknown as OutlineConfirmData }
  }
  if (runtime.outlineConfirmed) {
    return { code: 409, message: '大纲已确认', data: null as unknown as OutlineConfirmData }
  }

  runtime.outlineConfirmed = true
  const confirmedAt = new Date().toISOString()
  patchTask(taskId, { status: 'slide_planning', ui_step: 5, slide_count: 0 })
  startSlideGeneration(taskId)

  return {
    code: 200,
    message: 'success',
    data: {
      status: 'slide_planning',
      ui_step: 5,
      confirmed_at: confirmedAt,
    },
  }
}
