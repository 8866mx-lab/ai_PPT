import api from './api'
import { mockConfirmOutline, mockGetOutline, mockUpdateOutline } from '@/mocks'
import type {
  ApiResponse,
  OutlineConfirmData,
  OutlineData,
  OutlinePage,
  OutlineUpdateData,
} from '@/types'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export async function getOutline(taskId: string): Promise<ApiResponse<OutlineData>> {
  if (USE_MOCK) return mockGetOutline(taskId)
  const res = await api.get<ApiResponse<OutlineData>>(`/tasks/${taskId}/outline`)
  return res.data
}

export async function updateOutline(
  taskId: string,
  pages: OutlinePage[]
): Promise<ApiResponse<OutlineUpdateData>> {
  if (USE_MOCK) return mockUpdateOutline(taskId, pages)
  const res = await api.put<ApiResponse<OutlineUpdateData>>(`/tasks/${taskId}/outline`, { pages })
  return res.data
}

export async function confirmOutline(taskId: string): Promise<ApiResponse<OutlineConfirmData>> {
  if (USE_MOCK) return mockConfirmOutline(taskId)
  const res = await api.post<ApiResponse<OutlineConfirmData>>(`/tasks/${taskId}/outline/confirm`)
  return res.data
}
