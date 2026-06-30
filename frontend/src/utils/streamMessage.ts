import type { AgentEvent } from '@/types/workflow'

const INTERNAL_STAGE_LABEL = /^开始 [A-Z][A-Z0-9_]+$/

/** Gate-only status lines — not useful as standalone Timeline narration. */
const GATE_STATUS_MESSAGES = new Set([
  '需求已确认',
  '请确认需求要点',
  '准备开始',
])

export function isInternalStageLabel(msg: string): boolean {
  return INTERNAL_STAGE_LABEL.test(msg.trim())
}

export function isGateOnlyStreamMessage(msg: string): boolean {
  return GATE_STATUS_MESSAGES.has(msg.trim())
}

export function streamMessageFromWorkflowEvent(event: AgentEvent, previous: string): string {
  const payloadMsg = event.publicPayload?.message
  if (typeof payloadMsg === 'string' && payloadMsg.trim()) {
    if (isInternalStageLabel(payloadMsg)) return previous
    return payloadMsg.trim()
  }

  if (event.type === 'stage.started' || event.type === 'tool.started' || event.type === 'tool.completed') {
    return previous
  }

  if (event.type === 'agent.narration' || event.type === 'agent.plan' || event.type === 'agent.plan.step') {
    return previous
  }

  if (event.label && !isInternalStageLabel(event.label)) {
    if (event.type === 'stage.progress' || event.type === 'stage.completed') {
      return event.label
    }
  }

  return previous
}

export function streamMessageFromSnapshot(
  snapshot: { stage_progress?: Record<string, unknown>; current_stage?: string } | null
): string {
  if (!snapshot) return ''
  const stage = String(snapshot.current_stage ?? 'INIT')
  if (stage === 'INIT') return ''
  const msg = snapshot.stage_progress?.message
  if (typeof msg !== 'string' || !msg.trim()) return ''
  if (isInternalStageLabel(msg) || isGateOnlyStreamMessage(msg)) return ''
  return msg.trim()
}
