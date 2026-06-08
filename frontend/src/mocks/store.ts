import type {
  EvidenceData,
  Message,
  OutlinePage,
  PlanStep,
  SlideListItem,
  TaskStatus,
  UiStep,
  UploadedFileData,
} from '@/types'
import {
  buildSlideItems,
  DEFAULT_EVIDENCE,
  DEFAULT_OUTLINE_PAGES,
  DEFAULT_PLAN_STEPS,
  DEMO_MESSAGES,
} from './data'
import type { MockTaskEntity } from './tasks'

export interface TaskRuntimeData {
  messages: Message[]
  planSteps: PlanStep[]
  evidence: EvidenceData | null
  outlinePages: OutlinePage[]
  slides: SlideListItem[]
  files: UploadedFileData[]
  outlineConfirmed: boolean
  agentRunning: boolean
}

const runtimeStore = new Map<string, TaskRuntimeData>()

let msgCounter = 100
let fileCounter = 100

export function generateMessageId(): string {
  return `msg-${++msgCounter}`
}

export function generateFileId(): string {
  return `file-${++fileCounter}`
}

export function nowIso(): string {
  return new Date().toISOString()
}

export function getRuntime(taskId: string): TaskRuntimeData {
  let data = runtimeStore.get(taskId)
  if (!data) {
    data = {
      messages: [],
      planSteps: [],
      evidence: null,
      outlinePages: [],
      slides: [],
      files: [],
      outlineConfirmed: false,
      agentRunning: false,
    }
    runtimeStore.set(taskId, data)
  }
  return data
}

export function initRuntimeForTask(task: MockTaskEntity): void {
  const data = getRuntime(task.id)

  if (task.id === 'mock-task-001') {
    data.messages = [...DEMO_MESSAGES]
    data.planSteps = [...DEFAULT_PLAN_STEPS]
    data.evidence = { ...DEFAULT_EVIDENCE, summary_points: [...DEFAULT_EVIDENCE.summary_points], sources: [...DEFAULT_EVIDENCE.sources] }
    data.outlinePages = DEFAULT_OUTLINE_PAGES.map((p) => ({ ...p, bullet_points: [...p.bullet_points] }))
    data.slides = buildSlideItems(task.id, task.page_count)
    data.outlineConfirmed = true
    return
  }

  if (task.id === 'mock-task-003') {
    data.messages = [
      {
        id: 'msg-101',
        task_id: task.id,
        role: 'user',
        content: '帮我做一份 AI Agent 发展史的课件，面向产品经理，8 页左右，风格简洁专业。',
        created_at: '2026-06-07T09:01:00+08:00',
      },
      {
        id: 'msg-102',
        task_id: task.id,
        role: 'assistant',
        content: '已识别为课程讲义场景，受众是否面向产品经理？',
        created_at: '2026-06-07T09:01:05+08:00',
      },
    ]
    data.planSteps = DEFAULT_PLAN_STEPS.map((s) => ({ ...s }))
    data.evidence = { ...DEFAULT_EVIDENCE, summary_points: [...DEFAULT_EVIDENCE.summary_points], sources: [...DEFAULT_EVIDENCE.sources] }
    data.outlinePages = DEFAULT_OUTLINE_PAGES.map((p) => ({ ...p, bullet_points: [...p.bullet_points] }))
    data.outlineConfirmed = false
    return
  }
}

export function clearRuntime(taskId: string): void {
  runtimeStore.delete(taskId)
}

export function updateMockTask(
  taskId: string,
  patch: Partial<Pick<MockTaskEntity, 'status' | 'ui_step' | 'title' | 'scene_type' | 'slide_count' | 'style' | 'audience'>>
): void {
  // re-exported from tasks.ts via callback
  onTaskUpdate?.(taskId, patch)
}

let onTaskUpdate: ((taskId: string, patch: Partial<MockTaskEntity>) => void) | null = null

export function setTaskUpdateHandler(handler: (taskId: string, patch: Partial<MockTaskEntity>) => void): void {
  onTaskUpdate = handler
}

export function statusToUiStep(status: TaskStatus): UiStep {
  if (status === 'understanding' || status === 'clarifying') return 1
  if (status === 'planning') return 2
  if (status === 'collecting' || status === 'summarizing') return 3
  if (status === 'outlining' || status === 'awaiting_outline_confirm') return 4
  if (
    status === 'slide_planning' ||
    status === 'asset_matching' ||
    status === 'generating_html' ||
    status === 'verifying' ||
    status === 'regenerating'
  )
    return 5
  if (status === 'completed') return 6
  return 1
}
