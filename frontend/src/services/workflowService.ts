import api from './api'
import axios from 'axios'
import type { ApiResponse } from '@/types'
import type { ClarificationResponse, ConfirmActionData } from '@/types/workflow'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

function parseApiError(error: unknown, fallback: string): ApiResponse<never> {
  if (axios.isAxiosError(error) && error.response?.data && typeof error.response.data === 'object') {
    const body = error.response.data as { code?: number; message?: string }
    return {
      code: body.code ?? error.response.status,
      message: body.message ?? fallback,
      data: undefined as never,
    }
  }
  return { code: 500, message: fallback, data: undefined as never }
}

async function mockOk(taskId: string, stage = 'REQUIREMENT_CONFIRMED'): Promise<ApiResponse<ConfirmActionData>> {
  return {
    code: 200,
    message: 'ok',
    data: { ok: true, taskId, currentStage: stage, idempotent: false },
  }
}

export async function getClarification(taskId: string): Promise<ApiResponse<ClarificationResponse>> {
  if (USE_MOCK) {
    return {
      code: 200,
      message: 'ok',
      data: {
        form: { round: 1, maxRounds: 1, mode: 'normal', questions: [], summary: [], skipped: true },
        brief: null,
      },
    }
  }
  const res = await api.get<ApiResponse<ClarificationResponse>>(`/tasks/${taskId}/clarification`)
  return res.data
}

export async function updateBrief(
  taskId: string,
  answers: Record<string, unknown>
): Promise<ApiResponse<{ ok: boolean; brief: Record<string, unknown> }>> {
  if (USE_MOCK) return { code: 200, message: 'ok', data: { ok: true, brief: {} } }
  const res = await api.put(`/tasks/${taskId}/brief`, { answers })
  return res.data
}

export async function submitClarification(
  taskId: string,
  answers: Record<string, unknown>,
  submitMode: 'manual' | 'auto_timeout' = 'manual'
): Promise<ApiResponse<ConfirmActionData>> {
  if (USE_MOCK) return mockOk(taskId)
  const res = await api.post<ApiResponse<ConfirmActionData>>(`/tasks/${taskId}/clarification/submit`, {
    answers,
    submitMode,
  })
  return res.data
}

export async function confirmRequirements(taskId: string): Promise<ApiResponse<ConfirmActionData>> {
  if (USE_MOCK) return mockOk(taskId)
  const res = await api.post<ApiResponse<ConfirmActionData>>(`/tasks/${taskId}/requirements/confirm`)
  return res.data
}

export async function confirmTheme(taskId: string): Promise<ApiResponse<ConfirmActionData>> {
  if (USE_MOCK) return mockOk(taskId, 'STYLE_CONFIRMED')
  const res = await api.post<ApiResponse<ConfirmActionData>>(`/tasks/${taskId}/theme/confirm`)
  return res.data
}

export async function pauseTask(taskId: string): Promise<ApiResponse<{ ok: boolean; taskId: string }>> {
  if (USE_MOCK) return { code: 200, message: 'ok', data: { ok: true, taskId } }
  const res = await api.post(`/tasks/${taskId}/pause`)
  return res.data
}

export async function resumeTask(taskId: string): Promise<ApiResponse<{ ok: boolean; taskId: string }>> {
  if (USE_MOCK) return { code: 200, message: 'ok', data: { ok: true, taskId } }
  const res = await api.post(`/tasks/${taskId}/resume`)
  return res.data
}

export async function cancelTask(taskId: string): Promise<ApiResponse<{ ok: boolean; taskId: string }>> {
  if (USE_MOCK) return { code: 200, message: 'ok', data: { ok: true, taskId } }
  const res = await api.post(`/tasks/${taskId}/cancel`)
  return res.data
}

export async function retryTask(taskId: string): Promise<ApiResponse<{ ok: boolean; taskId: string }>> {
  if (USE_MOCK) return { code: 200, message: 'ok', data: { ok: true, taskId } }
  try {
    const res = await api.post<ApiResponse<{ ok: boolean; taskId: string }>>(`/tasks/${taskId}/retry`)
    return res.data
  } catch (error) {
    return parseApiError(error, '重试失败')
  }
}

export async function continueGeneration(
  taskId: string
): Promise<ApiResponse<{ ok: boolean; taskId: string }>> {
  if (USE_MOCK) return { code: 200, message: 'ok', data: { ok: true, taskId } }
  try {
    const res = await api.post<ApiResponse<{ ok: boolean; taskId: string }>>(`/tasks/${taskId}/continue`)
    return res.data
  } catch (error) {
    return parseApiError(error, '继续生成失败')
  }
}
