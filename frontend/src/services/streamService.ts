import type { SseEvent } from '@/types'
import { subscribeTaskStream } from '@/mocks'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export type StreamCallback = (event: SseEvent) => void

const RECONNECT_DELAY_MS = 2000

export function connectTaskStream(taskId: string, onEvent: StreamCallback): () => void {
  if (USE_MOCK) {
    return subscribeTaskStream(taskId, onEvent)
  }

  const base = import.meta.env.VITE_API_BASE_URL || '/api'
  let source: EventSource | null = null
  let closed = false
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null

  const handler = (e: MessageEvent) => {
    try {
      const parsed = JSON.parse(e.data as string) as SseEvent['data']
      const eventType = (e.type || 'message') as SseEvent['event']
      onEvent({ event: eventType, data: parsed })
    } catch {
      // ignore malformed events
    }
  }

  const attach = (es: EventSource) => {
    es.addEventListener('status', handler)
    es.addEventListener('plan_step', handler)
    es.addEventListener('slide_progress', handler)
    es.addEventListener('slide_ready', handler)
    es.addEventListener('agent_error', handler)
    es.onerror = () => {
      es.close()
      if (!closed) {
        reconnectTimer = setTimeout(connect, RECONNECT_DELAY_MS)
      }
    }
  }

  const connect = () => {
    source = new EventSource(`${base}/tasks/${taskId}/stream`)
    attach(source)
  }

  connect()

  return () => {
    closed = true
    if (reconnectTimer) clearTimeout(reconnectTimer)
    source?.close()
  }
}
