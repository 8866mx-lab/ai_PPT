import api from './api'
import { mockGetMessages, mockSendMessage } from '@/mocks'
import type { ApiResponse, MessagesData, SendMessageData } from '@/types'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export async function getMessages(taskId: string): Promise<ApiResponse<MessagesData>> {
  if (USE_MOCK) return mockGetMessages(taskId)
  const res = await api.get<ApiResponse<MessagesData>>(`/tasks/${taskId}/messages`)
  return res.data
}

export async function sendMessage(
  taskId: string,
  content: string
): Promise<ApiResponse<SendMessageData>> {
  if (USE_MOCK) return mockSendMessage(taskId, content)
  const res = await api.post<ApiResponse<SendMessageData>>(`/tasks/${taskId}/messages`, { content })
  return res.data
}
