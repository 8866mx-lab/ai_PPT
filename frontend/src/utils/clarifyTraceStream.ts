import type { AgentEvent, ClarificationTraceEvent } from '@/types/workflow'

export function clarifyTraceFromEvent(event: AgentEvent): ClarificationTraceEvent[] | null {
  if (event.type !== 'clarify.trace') return null
  const accumulated = event.publicPayload?.accumulated
  if (!Array.isArray(accumulated)) return null
  return accumulated
    .filter((item): item is ClarificationTraceEvent => {
      return (
        typeof item === 'object' &&
        item !== null &&
        typeof (item as ClarificationTraceEvent).title === 'string'
      )
    })
    .map((item) => ({
      title: item.title,
      detail: String(item.detail ?? ''),
      status: item.status ?? 'done',
    }))
}

export function clarifyTraceElapsedFromEvent(event: AgentEvent): number | undefined {
  if (event.type !== 'clarify.trace') return undefined
  const ms = event.publicPayload?.elapsedMs
  return typeof ms === 'number' ? ms : undefined
}

export function latestClarifyTraceFromEvents(events: AgentEvent[]): {
  trace: ClarificationTraceEvent[]
  elapsedMs?: number
} {
  let trace: ClarificationTraceEvent[] = []
  let elapsedMs: number | undefined
  for (const ev of events) {
    const chunk = clarifyTraceFromEvent(ev)
    if (chunk?.length) trace = chunk
    const elapsed = clarifyTraceElapsedFromEvent(ev)
    if (elapsed != null) elapsedMs = elapsed
  }
  return { trace, elapsedMs }
}
