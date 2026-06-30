import { describe, expect, it } from 'vitest'
import { snapshotToTaskPatch } from '@/utils/snapshotMapper'
import type { TaskSnapshotData } from '@/types/workflow'

describe('snapshotMapper', () => {
  it('maps authoritative snapshot fields onto task detail patch', () => {
    const snap: TaskSnapshotData = {
      task_id: 'abc',
      status: 'awaiting_outline_confirm',
      current_stage: 'OUTLINE_GENERATED',
      ui_step: 4,
      progress: 0.55,
      stage_progress: { awaiting_outline_confirm: true },
      brief_version: 1,
      outline_version: 1,
      theme_version: 0,
      deck_version: 0,
      active_run_id: 'run-1',
      revision: 2,
      retry_count: 0,
      cancel_requested: false,
      research_skipped: false,
      last_error: null,
      artifacts: [],
      created_at: '2026-01-01',
      updated_at: '2026-01-02',
    }
    const patch = snapshotToTaskPatch(snap)
    expect(patch.id).toBe('abc')
    expect(patch.current_stage).toBe('OUTLINE_GENERATED')
    expect(patch.stage_progress?.awaiting_outline_confirm).toBe(true)
  })
})
