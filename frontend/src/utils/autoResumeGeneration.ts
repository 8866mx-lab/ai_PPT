import { parseTaskStage } from '@/types'
import type { TaskSnapshotData } from '@/types/workflow'

/** Silent backend resume when slide batch stalled — no user confirmation UI. */
export function shouldAutoResumeGeneration(
  snapshot: TaskSnapshotData | null,
  slidesDone: number
): boolean {
  if (!snapshot) return false
  const sp = snapshot.stage_progress ?? {}
  if (sp.awaiting_clarification || sp.awaiting_outline_confirm) return false

  const stage = parseTaskStage(snapshot.current_stage)
  if (
    stage === 'FAILED_RETRYABLE' ||
    stage === 'FAILED_FINAL' ||
    stage === 'DONE' ||
    stage === 'PREVIEW_READY' ||
    stage === 'PAUSED'
  ) {
    return false
  }

  const expected = Number(sp.page_count) || 0
  if (expected <= 1) return false
  return slidesDone < expected
}
