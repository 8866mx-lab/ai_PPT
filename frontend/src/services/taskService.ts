import api from './api'
import { mockGetTasks, mockGetTask, mockCreateTask, mockDeleteTask } from '@/mocks'
import type {
  ApiResponse,
  PaginatedData,
  TaskListItem,
  TaskCreateData,
  TaskDeleteData,
  TaskDetailData,
} from '@/types'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export async function getTasks(keyword?: string): Promise<ApiResponse<PaginatedData<TaskListItem>>> {
  if (USE_MOCK) return mockGetTasks(keyword)
  const params = keyword ? { keyword } : {}
  const res = await api.get<ApiResponse<PaginatedData<TaskListItem>>>('/tasks', { params })
  return res.data
}

export async function createTask(title?: string): Promise<ApiResponse<TaskCreateData>> {
  if (USE_MOCK) return mockCreateTask(title)
  const res = await api.post<ApiResponse<TaskCreateData>>('/tasks', { title: title || '未命名任务' })
  return res.data
}

export async function getTask(taskId: string): Promise<ApiResponse<TaskDetailData>> {
  if (USE_MOCK) return mockGetTask(taskId)
  const res = await api.get<ApiResponse<TaskDetailData>>(`/tasks/${taskId}`)
  return res.data
}

export async function deleteTask(taskId: string): Promise<ApiResponse<TaskDeleteData>> {
  if (USE_MOCK) return mockDeleteTask(taskId)
  const res = await api.delete<ApiResponse<TaskDeleteData>>(`/tasks/${taskId}`)
  return res.data
}
