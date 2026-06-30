import { describe, expect, it } from 'vitest'
import {
  isGateOnlyStreamMessage,
  isInternalStageLabel,
  streamMessageFromSnapshot,
  streamMessageFromWorkflowEvent,
} from '@/utils/streamMessage'

describe('streamMessage', () => {
  it('detects internal stage labels', () => {
    expect(isInternalStageLabel('开始 EVIDENCE_READY')).toBe(true)
    expect(isInternalStageLabel('证据材料已就绪')).toBe(false)
  })

  it('does not promote stage.started label to streamMessage', () => {
    const next = streamMessageFromWorkflowEvent(
      {
        eventId: '1',
        taskId: 't1',
        runId: null,
        sequence: 1,
        stage: 'EVIDENCE_READY',
        type: 'stage.started',
        label: '开始 EVIDENCE_READY',
        progress: null,
        publicPayload: {},
        createdAt: '',
      },
      ''
    )
    expect(next).toBe('')
  })

  it('returns empty streamMessage for INIT snapshot', () => {
    expect(
      streamMessageFromSnapshot({
        current_stage: 'INIT',
        stage_progress: { message: '证据材料已就绪' },
      })
    ).toBe('')
  })

  it('filters gate-only messages from snapshot', () => {
    expect(
      streamMessageFromSnapshot({
        current_stage: 'REQUIREMENT_CONFIRMED',
        stage_progress: { message: '需求已确认' },
      })
    ).toBe('')
  })

  it('keeps meaningful progress messages', () => {
    expect(
      streamMessageFromSnapshot({
        current_stage: 'RESEARCHING',
        stage_progress: { message: '正在规划检索任务' },
      })
    ).toBe('正在规划检索任务')
  })

  it('identifies gate-only messages', () => {
    expect(isGateOnlyStreamMessage('需求已确认')).toBe(true)
  })
})
