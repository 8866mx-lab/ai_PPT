import type { ApiResponse, MessagesData, SendMessageData } from '@/types'
import { findTask, patchTask } from './tasks'
import { generateMessageId, getRuntime, nowIso, statusToUiStep } from './store'
import { startAgentFlow } from './stream'

/** GET /api/tasks/{task_id}/messages */
export function mockGetMessages(taskId: string): ApiResponse<MessagesData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as MessagesData }
  }
  const runtime = getRuntime(taskId)
  return {
    code: 200,
    message: 'success',
    data: { items: [...runtime.messages] },
  }
}

/** POST /api/tasks/{task_id}/messages */
export function mockSendMessage(taskId: string, content: string): ApiResponse<SendMessageData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as SendMessageData }
  }

  const generatingStatuses = [
    'slide_planning',
    'asset_matching',
    'generating_html',
    'verifying',
    'regenerating',
  ]
  if (generatingStatuses.includes(task.status)) {
    return { code: 409, message: '任务正在生成中，请稍后再发送', data: null as unknown as SendMessageData }
  }

  const runtime = getRuntime(taskId)
  const msg = {
    id: generateMessageId(),
    role: 'user' as const,
    content,
    created_at: nowIso(),
  }
  runtime.messages.push({ ...msg, task_id: taskId })

  if (task.status === 'created' || task.status === 'understanding') {
    startAgentFlow(taskId, content)
    patchTask(taskId, { status: 'understanding', ui_step: 1, title: content.slice(0, 30) || task.title })
    return {
      code: 200,
      message: 'success',
      data: {
        message: msg,
        task_status: 'understanding',
        ui_step: 1,
      },
    }
  }

  if (task.status === 'completed') {
    const assistantMsg = {
      id: generateMessageId(),
      task_id: taskId,
      role: 'assistant' as const,
      content: '已收到修改指令，将在后续版本中支持局部重生成演示。',
      created_at: nowIso(),
    }
    runtime.messages.push(assistantMsg)
    return {
      code: 200,
      message: 'success',
      data: { message: msg, task_status: 'completed', ui_step: 6 },
    }
  }

  const nextStatus = task.status
  return {
    code: 200,
    message: 'success',
    data: {
      message: msg,
      task_status: nextStatus,
      ui_step: statusToUiStep(nextStatus),
    },
  }
}
