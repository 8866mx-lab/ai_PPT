import { describe, expect, it } from 'vitest'
import {
  AGENT_STAGE_CARDS,
  canRegenerateSlideFromChat,
  getAgentCardState,
  inputPlaceholderForStage,
  shouldShowAgentStageCards,
  shouldStickStreamToBottom,
} from '@/utils/agentStageCards'

describe('agentStageCards', () => {
  it('maps snapshot stages to agent card states', () => {
    expect(getAgentCardState('understanding', 'INTENT_PARSED')).toBe('running')
    expect(getAgentCardState('understanding', 'CLARIFYING')).toBe('done')
    expect(getAgentCardState('clarifying', 'INTENT_PARSED')).toBe('pending')
    expect(getAgentCardState('clarifying', 'CLARIFYING')).toBe('running')
    expect(getAgentCardState('planning', 'REQUIREMENT_CONFIRMED')).toBe('running')
    expect(getAgentCardState('collecting', 'RESEARCHING')).toBe('running')
    expect(getAgentCardState('summarizing', 'EVIDENCE_READY')).toBe('running')
    expect(getAgentCardState('outlining', 'OUTLINE_GENERATED')).toBe('running')
    expect(getAgentCardState('outlining', 'SLIDE_PLANNING')).toBe('done')
    expect(getAgentCardState('understanding', 'SLIDE_PLANNING')).toBe('done')
  })

  it('marks all agent cards done once slide generation starts', () => {
    for (const card of AGENT_STAGE_CARDS) {
      expect(getAgentCardState(card.id, 'CONTENT_GENERATING')).toBe('done')
      expect(getAgentCardState(card.id, 'DONE')).toBe('done')
    }
  })

  it('shows agent cards after leaving INIT or when messages exist', () => {
    expect(shouldShowAgentStageCards('INIT', false)).toBe(false)
    expect(shouldShowAgentStageCards('INIT', true)).toBe(true)
    expect(shouldShowAgentStageCards('INTENT_PARSED', false)).toBe(true)
  })

  it('derives input placeholder from current_stage', () => {
    expect(inputPlaceholderForStage('OUTLINE_GENERATED', false)).toContain('大纲')
    expect(inputPlaceholderForStage('DONE', false)).toContain('幻灯片')
    expect(inputPlaceholderForStage('HTML_RENDERING', true)).toContain('生成中')
  })

  it('allows chat regeneration only on completed-like stages', () => {
    expect(canRegenerateSlideFromChat('DONE')).toBe(true)
    expect(canRegenerateSlideFromChat('PREVIEW_READY')).toBe(true)
    expect(canRegenerateSlideFromChat('OUTLINE_GENERATED')).toBe(false)
  })

  it('disables stream stick-to-bottom at confirmation gates', () => {
    expect(shouldStickStreamToBottom('RESEARCHING', null)).toBe(true)
    expect(shouldStickStreamToBottom('OUTLINE_GENERATED', 'outline')).toBe(false)
    expect(shouldStickStreamToBottom('CLARIFYING', 'clarification')).toBe(false)
  })
})
