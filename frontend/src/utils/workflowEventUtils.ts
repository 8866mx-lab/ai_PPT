import type { AgentEvent } from '@/types/workflow'

const SENSITIVE_KEYS = [
  'token',
  'prompt',
  'raw',
  'model_response',
  'modelResponse',
  'reasoning',
  'chain_of_thought',
  'system_prompt',
  'systemPrompt',
]

const PROGRESS_TYPES = new Set(['stage.progress', 'tool.started'])

export function isSensitivePayload(payload: Record<string, unknown>): boolean {
  return Object.keys(payload).some((k) =>
    SENSITIVE_KEYS.some((s) => k.toLowerCase().includes(s.toLowerCase()))
  )
}

export function shouldDisplayEvent(event: AgentEvent): boolean {
  if (isSensitivePayload(event.publicPayload)) return false
  const label = event.label?.toLowerCase() ?? ''
  if (label.includes('token') || label.includes('prompt')) return false
  return true
}

export function shouldApplyEvent(sequence: number, lastSequence: number): boolean {
  return sequence > lastSequence
}

export function mergeDisplayEvents(events: AgentEvent[]): AgentEvent[] {
  const visible = events.filter(shouldDisplayEvent)
  const merged: AgentEvent[] = []
  let progressBucket: AgentEvent | null = null

  for (const ev of visible) {
    if (PROGRESS_TYPES.has(ev.type)) {
      progressBucket = ev
      continue
    }
    if (progressBucket) {
      merged.push(progressBucket)
      progressBucket = null
    }
    merged.push(ev)
  }
  if (progressBucket) merged.push(progressBucket)
  return merged
}

export function eventStatusLabel(event: AgentEvent): 'success' | 'failed' | 'retry' | 'info' {
  if (event.type === 'stage.failed') return 'failed'
  if (event.type === 'task.cancelled') return 'failed'
  if (event.type === 'stage.completed' || event.type === 'tool.completed' || event.type === 'artifact.created') {
    return 'success'
  }
  if (event.type === 'confirmation.required') return 'info'
  return 'info'
}

export function toolCategoryFromEvent(event: AgentEvent): string {
  const payload = event.publicPayload ?? {}
  if (typeof payload.tool === 'string') return payload.tool
  if (typeof payload.toolCategory === 'string') return payload.toolCategory
  if (event.type.startsWith('tool.')) return '工具'
  if (event.type.startsWith('stage.')) return '阶段'
  if (event.type === 'artifact.created') return '产物'
  if (event.type === 'confirmation.required') return '确认'
  return '工作流'
}

export function artifactHintFromEvent(event: AgentEvent): string {
  const p = event.publicPayload ?? {}
  if (typeof p.artifact_type === 'string') return p.artifact_type
  if (typeof p.artifactType === 'string') return p.artifactType
  if (typeof p.source_count === 'number') return `${p.source_count} 个来源`
  if (typeof p.sourceCount === 'number') return `${p.sourceCount} 个来源`
  if (typeof p.reason === 'string') return p.reason
  return ''
}
