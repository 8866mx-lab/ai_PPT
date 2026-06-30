import { describe, expect, it } from 'vitest'
import type { AgentEvent } from '@/types/workflow'
import {
  mergeDisplayEvents,
  shouldApplyEvent,
  shouldDisplayEvent,
} from '@/utils/workflowEventUtils'

function makeEvent(partial: Partial<AgentEvent> & { sequence: number }): AgentEvent {
  return {
    eventId: `e-${partial.sequence}`,
    taskId: 't1',
    runId: null,
    stage: 'RESEARCHING',
    type: 'stage.progress',
    label: 'progress',
    progress: 0.5,
    publicPayload: {},
    createdAt: '2026-01-01T00:00:00Z',
    ...partial,
  }
}

describe('workflowEventUtils', () => {
  it('ignores stale sequences', () => {
    expect(shouldApplyEvent(5, 10)).toBe(false)
    expect(shouldApplyEvent(11, 10)).toBe(true)
  })

  it('filters sensitive payload keys', () => {
    const ev = makeEvent({
      sequence: 1,
      publicPayload: { system_prompt: 'secret' },
    })
    expect(shouldDisplayEvent(ev)).toBe(false)
  })

  it('merges consecutive progress events', () => {
    const events = [
      makeEvent({ sequence: 1, type: 'stage.progress', label: 'a' }),
      makeEvent({ sequence: 2, type: 'stage.progress', label: 'b' }),
      makeEvent({ sequence: 3, type: 'stage.completed', label: 'done' }),
    ]
    const merged = mergeDisplayEvents(events)
    expect(merged).toHaveLength(2)
    expect(merged[0].label).toBe('b')
    expect(merged[1].type).toBe('stage.completed')
  })
})
