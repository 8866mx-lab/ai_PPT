import { describe, expect, it } from 'vitest'
import type { AgentEvent } from '@/types/workflow'
import {
  clarifyTraceFromEvent,
  latestClarifyTraceFromEvents,
} from '@/utils/clarifyTraceStream'

describe('clarifyTraceStream', () => {
  const sampleEvent: AgentEvent = {
    eventId: '1',
    taskId: 't1',
    runId: null,
    sequence: 1,
    stage: 'CLARIFYING',
    type: 'clarify.trace',
    label: '梳理演示目标',
    progress: null,
    publicPayload: {
      accumulated: [
        { title: '阅读你的描述', detail: '…', status: 'done' },
        { title: '梳理演示目标', detail: '技术分享', status: 'active' },
      ],
      elapsedMs: 1500,
    },
    createdAt: '',
  }

  it('parses accumulated trace from clarify.trace event', () => {
    const trace = clarifyTraceFromEvent(sampleEvent)
    expect(trace).toHaveLength(2)
    expect(trace?.[1].status).toBe('active')
  })

  it('picks latest trace from event list', () => {
    const { trace, elapsedMs } = latestClarifyTraceFromEvents([sampleEvent])
    expect(trace[1].title).toBe('梳理演示目标')
    expect(elapsedMs).toBe(1500)
  })
})
