import type { MessageRole, TaskStatus, UiStep } from './task'

/** GET /api/tasks/{id}/messages — item */
export interface Message {
  id: string
  task_id: string
  role: MessageRole
  content: string
  created_at: string
}

/** GET /api/tasks/{id}/messages — response data */
export interface MessagesData {
  items: Message[]
}

/** POST /api/tasks/{id}/messages — response data */
export interface SendMessageData {
  message: {
    id: string
    role: MessageRole
    content: string
    created_at: string
  }
  task_status: TaskStatus
  ui_step: UiStep
}
