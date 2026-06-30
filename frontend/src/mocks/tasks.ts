import type { ApiResponse, PaginatedData, TaskCreateData, TaskDeleteData, TaskDetailData, TaskListItem } from '@/types'
import { LEGACY_STATUS_TO_STAGE } from '@/types'
import { clearRuntime, getRuntime, initRuntimeForTask, setTaskUpdateHandler } from './store'

function stageForStatus(status: TaskListItem['status']): TaskListItem['current_stage'] {
  return LEGACY_STATUS_TO_STAGE[status]
}

/** Internal mock store for tasks (allows mutation at runtime) */
export interface MockTaskEntity {
  id: string
  title: string
  scene_type: 'work_report' | 'course_lecture' | 'general'
  status: TaskListItem['status']
  ui_step: TaskListItem['ui_step']
  page_count: number
  slide_count: number
  style: string
  audience: string
  current_slide_index: number | null
  created_at: string
  updated_at: string
}

let mockTasks: MockTaskEntity[] = [
  {
    id: 'mock-task-001',
    title: 'AI Agent 发展史课件',
    scene_type: 'course_lecture',
    status: 'completed',
    ui_step: 6,
    page_count: 8,
    slide_count: 8,
    style: '简洁专业',
    audience: '产品经理',
    current_slide_index: null,
    created_at: '2026-06-07T10:00:00+08:00',
    updated_at: '2026-06-07T10:35:00+08:00',
  },
  {
    id: 'mock-task-002',
    title: '公司年度总结汇报',
    scene_type: 'work_report',
    status: 'completed',
    ui_step: 6,
    page_count: 12,
    slide_count: 12,
    style: '商务正式',
    audience: '高管团队',
    current_slide_index: null,
    created_at: '2026-06-06T14:00:00+08:00',
    updated_at: '2026-06-06T15:20:00+08:00',
  },
  {
    id: 'mock-task-003',
    title: '产品功能介绍',
    scene_type: 'general',
    status: 'awaiting_outline_confirm',
    ui_step: 4,
    page_count: 8,
    slide_count: 0,
    style: '简洁专业',
    audience: '产品经理',
    current_slide_index: null,
    created_at: '2026-06-07T09:00:00+08:00',
    updated_at: '2026-06-07T09:45:00+08:00',
  },
]

let idCounter = 100

function generateId(): string {
  return `mock-task-${++idCounter}`
}

function now(): string {
  return new Date().toISOString()
}

function findTask(taskId: string): MockTaskEntity | undefined {
  return mockTasks.find((t) => t.id === taskId)
}

function patchTask(taskId: string, patch: Partial<MockTaskEntity>): void {
  const idx = mockTasks.findIndex((t) => t.id === taskId)
  if (idx >= 0) {
    mockTasks[idx] = { ...mockTasks[idx], ...patch, updated_at: now() }
  }
}

setTaskUpdateHandler(patchTask)

mockTasks.forEach(initRuntimeForTask)

/** GET /api/tasks */
export function mockGetTasks(keyword?: string): ApiResponse<PaginatedData<TaskListItem>> {
  let items = mockTasks
  if (keyword && keyword.trim()) {
    const kw = keyword.trim().toLowerCase()
    items = items.filter((t) => t.title.toLowerCase().includes(kw))
  }
  const taskListItems: TaskListItem[] = items.map((t) => ({
    id: t.id,
    title: t.title,
    scene_type: t.scene_type,
    status: t.status,
    current_stage: stageForStatus(t.status),
    ui_step: t.ui_step,
    page_count: t.page_count,
    slide_count: t.slide_count,
    created_at: t.created_at,
    updated_at: t.updated_at,
  }))
  return {
    code: 200,
    message: 'success',
    data: {
      items: taskListItems,
      total: taskListItems.length,
      page: 1,
      page_size: 50,
    },
  }
}

/** GET /api/tasks/{task_id} */
export function mockGetTask(taskId: string): ApiResponse<TaskDetailData> {
  const t = findTask(taskId)
  if (!t) {
    return { code: 404, message: '任务不存在', data: null as unknown as TaskDetailData }
  }
  return {
    code: 200,
    message: 'success',
    data: {
      id: t.id,
      title: t.title,
      scene_type: t.scene_type,
      status: t.status,
      current_stage: stageForStatus(t.status),
      ui_step: t.ui_step,
      page_count: t.page_count,
      style: t.style,
      audience: t.audience,
      current_slide_index: t.current_slide_index,
      progress: 0,
      stage_progress: {},
      brief_version: 0,
      outline_version: 0,
      theme_version: 0,
      deck_version: 0,
      active_run_id: null,
      revision: 1,
      retry_count: 0,
      cancel_requested: false,
      research_skipped: false,
      last_error: null,
      created_at: t.created_at,
      updated_at: t.updated_at,
    },
  }
}

/** POST /api/tasks */
export function mockCreateTask(title?: string): ApiResponse<TaskCreateData> {
  const t: MockTaskEntity = {
    id: generateId(),
    title: title || '未命名任务',
    scene_type: 'general',
    status: 'created',
    ui_step: 1,
    page_count: 10,
    slide_count: 0,
    style: '',
    audience: '',
    current_slide_index: null,
    created_at: now(),
    updated_at: now(),
  }
  mockTasks.unshift(t)
  initRuntimeForTask(t)
  return {
    code: 200,
    message: 'success',
    data: {
      id: t.id,
      title: t.title,
      scene_type: t.scene_type,
      status: t.status,
      current_stage: stageForStatus(t.status),
      ui_step: t.ui_step,
      page_count: t.page_count,
      style: t.style,
      audience: t.audience,
      created_at: t.created_at,
      updated_at: t.updated_at,
    },
  }
}

/** DELETE /api/tasks/{task_id} */
export function mockDeleteTask(taskId: string): ApiResponse<TaskDeleteData> {
  const before = mockTasks.length
  mockTasks = mockTasks.filter((t) => t.id !== taskId)
  clearRuntime(taskId)
  const deleted = mockTasks.length < before
  return { code: 200, message: 'success', data: { deleted } }
}

export { mockTasks, findTask, patchTask, getRuntime }
