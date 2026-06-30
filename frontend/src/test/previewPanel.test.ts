import { describe, expect, it } from 'vitest'
import { isGuideModeStage, shouldShowRightPanel, slidesWithHtml } from '@/utils/previewPanel'
import type { SlideListItem } from '@/types'

const slide = (html: string): SlideListItem => ({
  id: '1',
  index: 1,
  title: 'Test',
  html_code: html,
  verify_status: 'pass',
  updated_at: '',
})

describe('shouldShowRightPanel', () => {
  it('hides panel when no html_code', () => {
    expect(shouldShowRightPanel([])).toBe(false)
    expect(shouldShowRightPanel([slide('')])).toBe(false)
    expect(shouldShowRightPanel([slide('   ')])).toBe(false)
  })

  it('shows panel when at least one slide has html_code', () => {
    expect(shouldShowRightPanel([slide('<html></html>')])).toBe(true)
  })
})

describe('slidesWithHtml', () => {
  it('filters empty html slides', () => {
    expect(slidesWithHtml([slide(''), slide('<p>x</p>')])).toHaveLength(1)
  })
})

describe('isGuideModeStage', () => {
  it('detects clarify guide mode', () => {
    expect(isGuideModeStage('CLARIFYING', 'clarification')).toBe(true)
    expect(isGuideModeStage('CLARIFYING', null)).toBe(true)
    expect(isGuideModeStage('OUTLINE_GENERATED', 'clarification')).toBe(true)
    expect(isGuideModeStage('OUTLINE_GENERATED', 'outline')).toBe(false)
  })
})
