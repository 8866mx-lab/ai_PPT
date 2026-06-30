import { describe, expect, it } from 'vitest'
import {
  WORKBENCH_STEPS,
  confirmationKindFromSnapshot,
  isGeneratingStage,
  shouldShowClarificationHistory,
  shouldShowControlCard,
  shouldShowFailureControlCard,
  shouldShowGateControlCard,
  stageTitle,
  workbenchStepFromStage,
  workbenchStepState,
} from '@/utils/stageMapping'
import type { TaskSnapshotData } from '@/types/workflow'

describe('stageMapping', () => {
  it('maps backend stages to 6 workbench steps', () => {
    expect(workbenchStepFromStage('CLARIFYING')).toBe(1)
    expect(workbenchStepFromStage('RESEARCHING')).toBe(2)
    expect(workbenchStepFromStage('OUTLINE_GENERATED')).toBe(3)
    expect(workbenchStepFromStage('THEME_DRAFTED')).toBe(4)
    expect(workbenchStepFromStage('CONTENT_GENERATING')).toBe(5)
    expect(workbenchStepFromStage('VERIFYING')).toBe(6)
    expect(WORKBENCH_STEPS).toHaveLength(6)
  })

  it('returns human-readable stage titles', () => {
    expect(stageTitle('FAILED_RETRYABLE')).toBe('生成失败')
    expect(stageTitle('THEME_DRAFTED')).toBe('主题待确认')
  })

  it('detects generating stages', () => {
    expect(isGeneratingStage('HTML_RENDERING')).toBe(true)
    expect(isGeneratingStage('OUTLINE_GENERATED')).toBe(false)
  })

  it('derives confirmation kind from snapshot gates', () => {
    const snap: TaskSnapshotData = {
      task_id: 't1',
      status: 'clarifying',
      current_stage: 'CLARIFYING',
      ui_step: 1,
      progress: 0.1,
      stage_progress: { awaiting_clarification: true },
      brief_version: 0,
      outline_version: 0,
      theme_version: 0,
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
    }
    expect(confirmationKindFromSnapshot(snap)).toBe('clarification')
  })

  it('shows gate vs failure control cards separately', () => {
    expect(shouldShowGateControlCard('CLARIFYING', 'clarification')).toBe(true)
    expect(shouldShowGateControlCard('FAILED_RETRYABLE', null)).toBe(false)
    expect(shouldShowFailureControlCard('FAILED_RETRYABLE')).toBe(true)
    expect(shouldShowFailureControlCard('CLARIFYING')).toBe(false)
    expect(shouldShowControlCard('FAILED_RETRYABLE', null)).toBe(true)
    expect(shouldShowControlCard('EVIDENCE_READY', null)).toBe(false)
  })

  it('shows clarification history after submit', () => {
    const snap: TaskSnapshotData = {
      ...({
        task_id: 't1',
        status: 'researching',
        current_stage: 'EVIDENCE_READY',
        ui_step: 2,
        progress: 0.45,
        stage_progress: { clarification_submitted: true, question_count: 2 },
        brief_version: 1,
        outline_version: 0,
        theme_version: 0,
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
      } satisfies TaskSnapshotData),
    }
    expect(shouldShowClarificationHistory(snap, null)).toBe(true)
    expect(shouldShowClarificationHistory(snap, 'clarification')).toBe(false)
  })

  it('computes stepper visual state', () => {
    expect(workbenchStepState(2, 3, 'OUTLINE_GENERATED')).toBe('done')
    expect(workbenchStepState(3, 3, 'OUTLINE_GENERATED')).toBe('active')
    expect(workbenchStepState(4, 3, 'OUTLINE_GENERATED')).toBe('pending')
  })
})
