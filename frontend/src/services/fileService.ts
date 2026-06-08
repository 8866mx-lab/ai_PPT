import api from './api'
import { mockGetFiles, mockUploadFile } from '@/mocks'
import type { ApiResponse, UploadedFileData } from '@/types'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export interface UploadedFilesData {
  items: UploadedFileData[]
}

export async function getFiles(taskId: string): Promise<ApiResponse<UploadedFilesData>> {
  if (USE_MOCK) return mockGetFiles(taskId)
  const res = await api.get<ApiResponse<UploadedFilesData>>(`/tasks/${taskId}/files`)
  return res.data
}

export async function uploadFile(taskId: string, file: File): Promise<ApiResponse<UploadedFileData>> {
  if (USE_MOCK) return mockUploadFile(taskId, file)
  const form = new FormData()
  form.append('file', file)
  const res = await api.post<ApiResponse<UploadedFileData>>(`/tasks/${taskId}/files`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return res.data
}
