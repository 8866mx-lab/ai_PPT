import { describe, expect, it } from 'vitest'
import { normalizePlanByStage } from '@/utils/planStepProgress'
import type { AgentPlanView } from '@/components/agent-timeline/AgentTimeline.types'

const samplePlan: AgentPlanView = {
  planId: 'plan-1',
  title: '深入思考 · 总计：3 项任务',
  steps: [
    { stepId: 's1', stepIndex: 1, name: '检索', status: 'completed' },
    { stepId: 's2', stepIndex: 2, name: '归纳', status: 'completed' },
    { stepId: 's3', stepIndex: 3, name: '大纲', status: 'running' },
  ],
}

describe('normalizePlanByStage', () => {
  it('preserves plan step statuses when task failed', () => {
    const normalized = normalizePlanByStage(samplePlan, 'FAILED_RETRYABLE')
    expect(normalized.steps[0].status).toBe('completed')
    expect(normalized.steps[1].status).toBe('completed')
    expect(normalized.steps[2].status).toBe('running')
  })
})
