import type { SlideListItem } from '@/types'
import { parseTaskStage } from '@/types'

/**
 * Right preview column only when at least one slide has non-empty html_code.
 */
export function shouldShowRightPanel(slides: SlideListItem[]): boolean {
  return slides.some((s) => (s.html_code?.trim().length ?? 0) > 0)
}

export function slidesWithHtml(slides: SlideListItem[]): SlideListItem[] {
  return slides.filter((s) => (s.html_code?.trim().length ?? 0) > 0)
}

export function isGuideModeStage(currentStage: string, confirmationKind: string | null): boolean {
  const stage = parseTaskStage(currentStage)
  return stage === 'CLARIFYING' || confirmationKind === 'clarification'
}
