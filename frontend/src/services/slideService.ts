import api from './api'
import { mockGetSlide, mockGetSlides, mockRegenerateSlide } from '@/mocks'
import type { ApiResponse, SlideDetailData, SlideRegenerateData, SlidesData } from '@/types'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export async function getSlides(taskId: string): Promise<ApiResponse<SlidesData>> {
  if (USE_MOCK) return mockGetSlides(taskId)
  const res = await api.get<ApiResponse<SlidesData>>(`/tasks/${taskId}/slides`)
  return res.data
}

export async function getSlide(
  taskId: string,
  index: number
): Promise<ApiResponse<SlideDetailData>> {
  if (USE_MOCK) return mockGetSlide(taskId, index)
  const res = await api.get<ApiResponse<SlideDetailData>>(`/tasks/${taskId}/slides/${index}`)
  return res.data
}

export async function regenerateSlide(
  taskId: string,
  index: number,
  instruction: string
): Promise<ApiResponse<SlideRegenerateData>> {
  if (USE_MOCK) return mockRegenerateSlide(taskId, index, instruction)
  const res = await api.post<ApiResponse<SlideRegenerateData>>(
    `/tasks/${taskId}/slides/${index}/regenerate`,
    { instruction }
  )
  return res.data
}
