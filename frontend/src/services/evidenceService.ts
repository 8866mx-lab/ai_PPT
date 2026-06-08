import api from './api'
import { mockGetEvidence } from '@/mocks'
import type { ApiResponse, EvidenceData } from '@/types'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export async function getEvidence(taskId: string): Promise<ApiResponse<EvidenceData>> {
  if (USE_MOCK) return mockGetEvidence(taskId)
  const res = await api.get<ApiResponse<EvidenceData>>(`/tasks/${taskId}/evidence`)
  return res.data
}
