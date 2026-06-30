import { describe, expect, it } from 'vitest'
import { derivePageStatuses } from '@/utils/pageStatus'
import type { TaskSnapshotData } from '@/types/workflow'
import type { SlideListItem } from '@/types'

const baseSnapshot = (stage: string): TaskSnapshotData => ({
  task_id: 't1',
  status: 'generating_html',
  current_stage: stage,
  ui_step: 5,
  progress: 0.5,
  stage_progress: {},
  brief_version: 1,
  outline_version: 1,
  theme_version: 1,
  deck_version: 0,
  active_run_id: null,
  revision: 1,
  retry_count: 0,
  cancel_requested: false,
  research_skipped: false,
  last_error: null,
  artifacts: [],
  created_at: '',
  updated_at: '',
})

describe('pageStatus', () => {
  it('marks ready slides from slide list', () => {
    const slides: SlideListItem[] = [
      {
        id: 's1',
        index: 1,
        title: 'P1',
        html_code: '<div>ok</div>',
        verify_status: 'pass',
        updated_at: '',
      },
    ]
    const statuses = derivePageStatuses(baseSnapshot('HTML_RENDERING'), slides, 3, 2)
    expect(statuses[1]).toBe('ready')
    expect(statuses[2]).toBe('rendering')
    expect(statuses[3]).toBe('waiting')
  })

  it('marks failed slides from snapshot', () => {
    const snap = baseSnapshot('VERIFYING')
    snap.stage_progress = { failed_slides: [2] }
    const statuses = derivePageStatuses(snap, [], 3, null)
    expect(statuses[2]).toBe('failed')
  })
})
