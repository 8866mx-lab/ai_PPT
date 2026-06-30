import { describe, expect, it } from 'vitest'
import {
  briefSummaryFromForm,
  buildFallbackTrace,
  capPriorityQuestions,
  clarificationHistoryNote,
  clarificationHistoryTitle,
  priorityQuestionsFromForm,
  resolveClarificationSubmitMode,
  sourceLabel,
} from '@/utils/clarificationDisplay'
import type { ClarificationFormData, TaskSnapshotData } from '@/types/workflow'

describe('clarificationDisplay', () => {
  it('renders source labels for default and missing', () => {
    expect(sourceLabel('default')).toBe('默认')
    expect(sourceLabel('missing')).toBe('待确认')
    expect(sourceLabel('user')).toBe('用户提供')
  })

  it('caps priority questions at three', () => {
    const items = [1, 2, 3, 4, 5]
    expect(capPriorityQuestions(items)).toEqual([1, 2, 3])
  })

  it('prefers priorityQuestions over questions', () => {
    const form: ClarificationFormData = {
      round: 1,
      maxRounds: 1,
      mode: 'normal',
      questions: Array.from({ length: 5 }, (_, i) => ({
        questionId: `q${i}`,
        field: `f${i}`,
        question: `Q${i}`,
        type: 'text',
        options: [],
      })),
      priorityQuestions: [
        { questionId: 'p1', field: 'topic', question: '主题?', type: 'text', options: [] },
        { questionId: 'p2', field: 'audience', question: '受众?', type: 'text', options: [] },
      ],
      summary: [],
      skipped: false,
    }
    expect(priorityQuestionsFromForm(form)).toHaveLength(2)
  })

  it('builds fallback trace from snapshot stage_progress', () => {
    const snap: TaskSnapshotData = {
      task_id: 't1',
      status: 'clarifying',
      current_stage: 'CLARIFYING',
      ui_step: 1,
      progress: 0,
      stage_progress: {
        trace_events: [{ title: '已识别任务类型', detail: 'PPT', status: 'done' }],
      },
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
    const trace = buildFallbackTrace(snap, [])
    expect(trace[0].title).toBe('已识别任务类型')
  })

  it('builds brief summary fallback with default slide count', () => {
    const form: ClarificationFormData = {
      round: 1,
      maxRounds: 1,
      mode: 'normal',
      questions: [],
      summary: [
        { field: 'topic', label: '主题', value: 'AI' },
        { field: 'slideCountTarget', label: '页数', value: '8', isDefault: true },
      ],
      skipped: false,
    }
    const brief = briefSummaryFromForm(form, form.summary)
    expect(brief?.slideCount.source).toBe('default')
    expect(brief?.slideCount.value).toBe(8)
  })

  it('clarification history labels distinguish default paths', () => {
    expect(clarificationHistoryTitle('manual')).toBe('已确认需求')
    expect(clarificationHistoryTitle('skip_defaults')).toBe('已使用默认设置继续')
    expect(clarificationHistoryNote('skip_defaults')).toContain('全部跳过')
    expect(resolveClarificationSubmitMode({ clarification_skipped: true })).toBe('skip_defaults')
  })
})
