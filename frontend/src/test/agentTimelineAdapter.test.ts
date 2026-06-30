import { describe, expect, it } from 'vitest'
import { buildAgentTimeline } from '@/components/agent-timeline/agentTimelineAdapter'
import type { AgentEvent } from '@/types/workflow'

function agentEvent(partial: Partial<AgentEvent> & { sequence: number; type: string }): AgentEvent {
  return {
    eventId: `ev-${partial.sequence}`,
    taskId: 't1',
    runId: null,
    stage: 'RESEARCHING',
    label: '',
    progress: null,
    publicPayload: {},
    createdAt: '',
    ...partial,
  }
}

describe('buildAgentTimeline', () => {
  it('maps agent.narration events', () => {
    const items = buildAgentTimeline({
      workflowEvents: [
        agentEvent({
          sequence: 1,
          type: 'agent.narration',
          publicPayload: { role: 'planner', text: '我来帮你制作 PPT' },
        }),
      ],
      planSteps: [],
      snapshot: null,
      evidence: null,
      slides: [],
      pageStatuses: {},
      currentStage: 'RESEARCH_PLANNED',
      streamMessage: '',
    })
    expect(items).toHaveLength(1)
    expect(items[0].kind).toBe('narration')
    if (items[0].kind === 'narration') {
      expect(items[0].text).toContain('制作')
    }
  })

  it('merges agent.plan with step updates', () => {
    const items = buildAgentTimeline({
      workflowEvents: [
        agentEvent({
          sequence: 1,
          type: 'agent.plan',
          publicPayload: {
            planId: 'p1',
            title: '深入思考 · 总计：2 项任务',
            steps: [
              { stepId: 's1', stepIndex: 1, name: '搜集资料', status: 'pending' },
              { stepId: 's2', stepIndex: 2, name: '生成大纲', status: 'pending' },
            ],
          },
        }),
        agentEvent({
          sequence: 2,
          type: 'agent.plan.step',
          publicPayload: { planId: 'p1', stepId: 's1', stepIndex: 1, status: 'completed' },
        }),
      ],
      planSteps: [],
      snapshot: null,
      evidence: null,
      slides: [],
      pageStatuses: {},
      currentStage: 'RESEARCHING',
      streamMessage: '',
    })
    const plan = items.find((i) => i.kind === 'plan')
    expect(plan?.kind).toBe('plan')
    if (plan?.kind === 'plan') {
      expect(plan.plan.steps[0].status).toBe('completed')
    }
  })

  it('suppresses legacy stage narration when agent events exist', () => {
    const items = buildAgentTimeline({
      workflowEvents: [
        agentEvent({
          sequence: 1,
          type: 'agent.narration',
          publicPayload: { role: 'planner', text: '规划完成' },
        }),
        agentEvent({
          sequence: 2,
          type: 'stage.progress',
          publicPayload: { message: '证据材料已就绪' },
        }),
      ],
      planSteps: [],
      snapshot: null,
      evidence: null,
      slides: [],
      pageStatuses: {},
      currentStage: 'EVIDENCE_READY',
      streamMessage: '',
    })
    expect(items.some((i) => i.kind === 'narration' && i.text.includes('证据材料'))).toBe(false)
    expect(items.some((i) => i.kind === 'narration' && i.text.includes('规划完成'))).toBe(true)
  })

  it('filters internal stage.started labels', () => {
    const items = buildAgentTimeline({
      workflowEvents: [
        agentEvent({
          sequence: 1,
          type: 'stage.started',
          label: '开始 EVIDENCE_READY',
          publicPayload: { stage: 'EVIDENCE_READY' },
        }),
        agentEvent({
          sequence: 2,
          type: 'stage.progress',
          publicPayload: { message: '证据材料已就绪' },
        }),
      ],
      planSteps: [],
      snapshot: null,
      evidence: null,
      slides: [],
      pageStatuses: {},
      currentStage: 'EVIDENCE_READY',
      streamMessage: '',
    })
    expect(items.some((i) => i.kind === 'narration' && i.text.includes('开始 EVIDENCE'))).toBe(false)
    expect(items.some((i) => i.kind === 'narration' && i.text.includes('证据材料'))).toBe(true)
  })

  it('maps agent.verify.issue events after plan cards', () => {
    const items = buildAgentTimeline({
      workflowEvents: [
        agentEvent({
          sequence: 1,
          type: 'agent.presentation',
          publicPayload: { action: 'outline', detail: '演示大纲已生成' },
        }),
        agentEvent({
          sequence: 2,
          type: 'agent.verify.issue',
          publicPayload: { text: '第 1 页校验未通过', slideIndex: 1 },
        }),
        agentEvent({
          sequence: 3,
          type: 'agent.plan',
          publicPayload: {
            planId: 'p1',
            title: '深入思考 · 总计：6 项任务',
            steps: [
              { stepId: 's1', stepIndex: 1, name: '检索素材', status: 'completed' },
              { stepId: 's2', stepIndex: 2, name: '归纳证据', status: 'completed' },
              { stepId: 's3', stepIndex: 3, name: '构建大纲', status: 'completed' },
              { stepId: 's4', stepIndex: 4, name: '逐页规划', status: 'pending' },
            ],
          },
        }),
      ],
      planSteps: [],
      snapshot: { stage_progress: { page_count: 2 } } as never,
      evidence: null,
      slides: [],
      pageStatuses: {},
      outlinePageCount: 2,
      currentStage: 'OUTLINE_GENERATED',
      streamMessage: '',
    })
    const kinds = items.map((i) => i.kind)
    const planIdx = kinds.indexOf('plan')
    const verifyIdx = kinds.indexOf('verify')
    expect(planIdx).toBeGreaterThanOrEqual(0)
    expect(verifyIdx).toBeGreaterThan(planIdx)
  })

  it('expands macro plan into per-page tasks after outline', () => {
    const items = buildAgentTimeline({
      workflowEvents: [
        agentEvent({
          sequence: 1,
          type: 'agent.plan',
          publicPayload: {
            planId: 'p1',
            title: '深入思考 · 总计：6 项任务',
            steps: [
              { stepId: 's1', stepIndex: 1, name: '检索素材', status: 'completed' },
              { stepId: 's2', stepIndex: 2, name: '归纳证据', status: 'completed' },
              { stepId: 's3', stepIndex: 3, name: '构建大纲', status: 'completed' },
              { stepId: 's4', stepIndex: 4, name: '逐页规划', status: 'pending' },
              { stepId: 's5', stepIndex: 5, name: '配图', status: 'pending' },
              { stepId: 's6', stepIndex: 6, name: '生成HTML', status: 'pending' },
            ],
          },
        }),
      ],
      planSteps: [],
      snapshot: { stage_progress: { page_count: 3 } } as never,
      evidence: null,
      slides: [],
      pageStatuses: { 1: 'ready', 2: 'writing' },
      outlinePageCount: 3,
      currentStage: 'CONTENT_GENERATING',
      streamMessage: '',
    })
    const plan = items.find((i) => i.kind === 'plan')
    expect(plan?.kind).toBe('plan')
    if (plan?.kind === 'plan') {
      expect(plan.plan.steps).toHaveLength(6)
      expect(plan.plan.steps[3].name).toBe('制作第 1 页')
      expect(plan.plan.steps[3].status).toBe('completed')
      expect(plan.plan.steps[4].name).toBe('制作第 2 页')
      expect(plan.plan.steps[4].status).toBe('running')
      expect(plan.plan.steps[5].name).toBe('制作第 3 页')
    }
  })

  it('maps agent.verify.issue events', () => {
    const items = buildAgentTimeline({
      workflowEvents: [
        agentEvent({
          sequence: 1,
          type: 'agent.verify.issue',
          publicPayload: { text: '第 2 页校验未通过', slideIndex: 2 },
        }),
      ],
      planSteps: [],
      snapshot: null,
      evidence: null,
      slides: [],
      pageStatuses: {},
      currentStage: 'VERIFYING',
      streamMessage: '',
    })
    const issue = items.find((i) => i.kind === 'verify')
    expect(issue?.kind).toBe('verify')
    if (issue?.kind === 'verify') {
      expect(issue.text).toContain('校验')
    }
  })

  it('does not fall back to planSteps when agent events exist', () => {
    const items = buildAgentTimeline({
      workflowEvents: [
        agentEvent({
          sequence: 1,
          type: 'agent.narration',
          publicPayload: { role: 'planner', text: '规划检索' },
        }),
      ],
      planSteps: [
        {
          id: 'ps1',
          step_index: 1,
          name: '搜集资料',
          description: '',
          status: 'running',
        },
      ],
      snapshot: null,
      evidence: null,
      slides: [],
      pageStatuses: {},
      currentStage: 'RESEARCH_PLANNED',
      streamMessage: '',
    })
    expect(items.some((i) => i.kind === 'plan')).toBe(false)
  })

  it('shows research waiting narration after clarify', () => {
    const items = buildAgentTimeline({
      workflowEvents: [],
      planSteps: [],
      snapshot: null,
      evidence: null,
      slides: [],
      pageStatuses: {},
      currentStage: 'REQUIREMENT_CONFIRMED',
      streamMessage: '需求已确认',
    })
    expect(items.some((i) => i.kind === 'narration' && i.text.includes('规划资料'))).toBe(true)
    expect(items.some((i) => i.kind === 'narration' && i.text === '需求已确认')).toBe(false)
  })

  it('clamps prematurely completed plan steps by current stage', () => {
    const items = buildAgentTimeline({
      workflowEvents: [
        agentEvent({
          sequence: 1,
          type: 'agent.plan',
          publicPayload: {
            planId: 'p1',
            title: '深入思考 · 总计：6 项任务',
            steps: [
              { stepId: 's1', stepIndex: 1, name: '检索与素材收集', status: 'completed' },
              { stepId: 's2', stepIndex: 2, name: '证据归纳与筛选', status: 'completed' },
              { stepId: 's3', stepIndex: 3, name: '构建演示大纲', status: 'completed' },
              { stepId: 's4', stepIndex: 4, name: '逐页内容规划', status: 'completed' },
              { stepId: 's5', stepIndex: 5, name: '配图与视觉设计', status: 'completed' },
              { stepId: 's6', stepIndex: 6, name: '生成HTML演示文稿', status: 'completed' },
            ],
          },
        }),
      ],
      planSteps: [],
      snapshot: null,
      evidence: null,
      slides: [],
      pageStatuses: {},
      currentStage: 'EVIDENCE_READY',
      streamMessage: '',
    })
    const plan = items.find((i) => i.kind === 'plan')
    expect(plan?.kind).toBe('plan')
    if (plan?.kind === 'plan') {
      expect(plan.plan.steps.filter((s) => s.status === 'completed')).toHaveLength(2)
      expect(plan.plan.steps[2].status).toBe('pending')
    }
  })
})
