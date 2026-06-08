import type { TaskStatus, UiStep } from './task'
import type { VerifyStatus } from './task'

export type SseEventType = 'status' | 'plan_step' | 'slide_progress' | 'slide_ready' | 'error'

export interface SseStatusData {
  status: TaskStatus
  ui_step: UiStep
  message: string
}

export interface SsePlanStepData {
  step_index: number
  name: string
  status: 'pending' | 'running' | 'done' | 'failed'
}

export interface SseSlideProgressData {
  index: number
  total: number
  phase: string
}

export interface SseSlideReadyData {
  index: number
  verify_status: VerifyStatus
  preview_url: string
}

export interface SseErrorData {
  code: number
  message: string
}

export interface SseEvent {
  event: SseEventType
  data:
    | SseStatusData
    | SsePlanStepData
    | SseSlideProgressData
    | SseSlideReadyData
    | SseErrorData
}
