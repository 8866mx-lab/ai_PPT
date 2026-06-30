import type { SseEvent } from '@/types'
import type { AgentEvent, TaskSnapshotData } from '@/types/workflow'
import { subscribeTaskStream } from '@/mocks'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export type StreamCallback = (event: SseEvent | WorkflowStreamEvent) => void

export interface WorkflowStreamEvent {
  event: 'task.snapshot' | 'workflow' | SseEvent['event']
  data: TaskSnapshotData | AgentEvent | SseEvent['data'] | { snapshot: TaskSnapshotData }
}

export interface StreamConnectOptions {
  getAfterSequence?: () => number
  onConnected?: () => void
  onReconnecting?: () => void
}

const RECONNECT_BASE_MS = 2000
const RECONNECT_MAX_MS = 30000

const LEGACY_EVENTS = ['status', 'plan_step', 'slide_progress', 'slide_ready', 'agent_error'] as const

function reconnectDelayMs(attempt: number): number {
  const exp = RECONNECT_BASE_MS * 2 ** Math.min(attempt, 4)
  return Math.min(exp, RECONNECT_MAX_MS)
}

export function connectTaskStream(
  taskId: string,
  onEvent: StreamCallback,
  options?: StreamConnectOptions
): () => void {
  if (USE_MOCK) {
    return subscribeTaskStream(taskId, onEvent as (event: SseEvent) => void)
  }

  const base = import.meta.env.VITE_API_BASE_URL || '/api'
  let source: EventSource | null = null
  let closed = false
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null
  let reconnectAttempts = 0

  const dispatch = (eventName: string, raw: unknown) => {
    if (eventName === 'task.snapshot') {
      const payload = raw as { snapshot: TaskSnapshotData }
      onEvent({ event: 'task.snapshot', data: payload })
      return
    }
    if (eventName === 'workflow') {
      onEvent({ event: 'workflow', data: raw as AgentEvent })
      return
    }
    onEvent({ event: eventName as SseEvent['event'], data: raw as SseEvent['data'] })
  }

  const handler = (eventName: string) => (e: MessageEvent) => {
    try {
      const parsed = JSON.parse(e.data as string)
      dispatch(eventName, parsed)
    } catch {
      // ignore malformed events
    }
  }

  const attach = (es: EventSource) => {
    es.addEventListener('task.snapshot', handler('task.snapshot'))
    es.addEventListener('workflow', handler('workflow'))
    for (const name of LEGACY_EVENTS) {
      es.addEventListener(name, handler(name))
    }
    es.onopen = () => {
      reconnectAttempts = 0
      options?.onConnected?.()
    }
    es.onerror = () => {
      if (closed) return
      es.onerror = null
      es.close()
      if (!closed) {
        options?.onReconnecting?.()
        reconnectAttempts += 1
        reconnectTimer = setTimeout(connect, reconnectDelayMs(reconnectAttempts))
      }
    }
  }

  const connect = () => {
    if (closed) return
    const after = options?.getAfterSequence?.() ?? 0
    const qs = after > 0 ? `?after_sequence=${after}` : ''
    source = new EventSource(`${base}/tasks/${taskId}/stream${qs}`)
    attach(source)
  }

  connect()

  return () => {
    closed = true
    if (reconnectTimer) clearTimeout(reconnectTimer)
    if (source) {
      source.onerror = null
      source.close()
      source = null
    }
  }
}
