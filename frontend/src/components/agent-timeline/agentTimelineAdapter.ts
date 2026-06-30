import type { AgentEvent } from '@/types/workflow'
import type {
  AgentPlanStepView,
  AgentPlanView,
  AgentTimelineInput,
  PlanStepStatus,
  TimelineItem,
  VerifyTimelineItem,
} from './AgentTimeline.types'
import { mapLegacyStepStatus } from './AgentTimeline.types'
import { parseTaskStage, type TaskStage } from '@/types'
import { isGeneratingStage, isSlideGenerationStage } from '@/utils/stageMapping'
import {
  isGateOnlyStreamMessage,
  isInternalStageLabel,
} from '@/utils/streamMessage'
import { normalizePlanByStage } from '@/utils/planStepProgress'

const MACRO_PREP_STEPS = 3

const EXPAND_PLAN_STAGES = new Set<TaskStage>([
  'OUTLINE_GENERATED',
  'OUTLINE_CONFIRMED',
  'THEME_DRAFTED',
  'STYLE_CONFIRMED',
  'SLIDE_PLANNING',
  'CONTENT_GENERATING',
  'ASSET_GENERATING',
  'HTML_RENDERING',
  'VERIFYING',
  'PREVIEW_READY',
  'EDITING',
  'DONE',
])

function resolvePageCount(input: AgentTimelineInput): number {
  return (
    input.outlinePageCount ||
    Number(input.snapshot?.stage_progress?.page_count) ||
    input.slides.length ||
    Object.keys(input.pageStatuses).length ||
    0
  )
}

function shouldExpandPlanWithPages(stage: string, pageCount: number): boolean {
  if (pageCount <= 0) return false
  return EXPAND_PLAN_STAGES.has(parseTaskStage(stage))
}

function pageStepStatus(index: number, pageStatuses: AgentTimelineInput['pageStatuses']): PlanStepStatus {
  const st = pageStatuses[index] ?? 'waiting'
  if (st === 'ready') return 'completed'
  if (st === 'failed') return 'failed'
  if (['planning', 'writing', 'asset', 'rendering', 'verifying'].includes(st)) return 'running'
  return 'pending'
}

function expandPlanWithPerPageTasks(plan: AgentPlanView, input: AgentTimelineInput): AgentPlanView {
  const pageCount = resolvePageCount(input)
  if (!shouldExpandPlanWithPages(input.currentStage, pageCount)) {
    return normalizePlanByStage(plan, input.currentStage, pageCount)
  }

  const macroSteps =
    plan.steps.filter((s) => s.stepIndex <= MACRO_PREP_STEPS).length > 0
      ? plan.steps.filter((s) => s.stepIndex <= MACRO_PREP_STEPS)
      : plan.steps.slice(0, Math.min(MACRO_PREP_STEPS, plan.steps.length))

  const pageSteps: AgentPlanStepView[] = Array.from({ length: pageCount }, (_, i) => {
    const index = i + 1
    return {
      stepId: `page-${index}`,
      stepIndex: MACRO_PREP_STEPS + index,
      name: `制作第 ${index} 页`,
      status: pageStepStatus(index, input.pageStatuses),
    }
  })

  const merged: AgentPlanView = {
    ...plan,
    title: `深入思考 · 总计：${macroSteps.length + pageSteps.length} 项任务`,
    steps: [...macroSteps, ...pageSteps],
  }
  return normalizePlanByStage(merged, input.currentStage, pageCount)
}

/** Slide verify cards belong after macro plan + per-page tasks, not before outline. */
function reorderTimelineItems(items: TimelineItem[]): TimelineItem[] {
  const flow: TimelineItem[] = []
  const slideVerify: VerifyTimelineItem[] = []

  for (const item of items) {
    if (item.kind === 'verify' && item.slideIndex != null) {
      slideVerify.push(item)
      continue
    }
    flow.push(item)
  }

  const bySeq = (a: TimelineItem, b: TimelineItem) => a.sequence - b.sequence
  flow.sort(bySeq)
  slideVerify.sort((a, b) => (a.slideIndex ?? 0) - (b.slideIndex ?? 0) || a.sequence - b.sequence)

  const plans = flow.filter((i) => i.kind === 'plan')
  const nonPlans = flow.filter((i) => i.kind !== 'plan')

  // Drop legacy synthetic slide plan when main plan already expanded with per-page steps.
  const filteredPlans = plans.filter((item) => {
    if (item.kind !== 'plan') return true
    if (!item.plan.planId.includes('slides')) return true
    const hasExpandedMain = plans.some(
      (p) => p.kind === 'plan' && !p.plan.planId.includes('slides') && p.plan.steps.length > MACRO_PREP_STEPS + 1
    )
    return !hasExpandedMain
  })

  filteredPlans.sort(bySeq)
  nonPlans.sort(bySeq)

  return [...nonPlans, ...filteredPlans, ...slideVerify]
}

function finalizePlan(plan: AgentPlanView, input: AgentTimelineInput): AgentPlanView {
  return expandPlanWithPerPageTasks(plan, input)
}

const AGENT_EVENT_TYPES = new Set([
  'agent.narration',
  'agent.plan',
  'agent.plan.step',
  'agent.search',
  'agent.read',
  'agent.summary',
  'agent.presentation',
  'agent.verify.issue',
])

function planFromPayload(payload: Record<string, unknown>): AgentPlanView {
  const stepsRaw = (payload.steps as Array<Record<string, unknown>>) ?? []
  const steps: AgentPlanStepView[] = stepsRaw.map((s, i) => ({
    stepId: String(s.stepId ?? s.step_id ?? `step-${i + 1}`),
    stepIndex: Number(s.stepIndex ?? s.step_index ?? i + 1),
    name: String(s.name ?? ''),
    description: s.description ? String(s.description) : undefined,
    status: (s.status as PlanStepStatus) ?? 'pending',
  }))
  return {
    planId: String(payload.planId ?? payload.plan_id ?? 'plan-main'),
    title: String(payload.title ?? `深入思考 · 总计：${steps.length} 项任务`),
    steps,
  }
}

function applyPlanStepUpdate(plans: Map<string, AgentPlanView>, payload: Record<string, unknown>) {
  const planId = String(payload.planId ?? payload.plan_id ?? '')
  const plan = plans.get(planId)
  if (!plan) return
  const stepId = String(payload.stepId ?? payload.step_id ?? '')
  const status = (payload.status as PlanStepStatus) ?? 'pending'
  plan.steps = plan.steps.map((s) =>
    s.stepId === stepId || s.stepIndex === Number(payload.stepIndex)
      ? { ...s, status }
      : s
  )
}

function eventToTimelineItem(event: AgentEvent): TimelineItem | null {
  const p = event.publicPayload ?? {}
  const base = {
    id: event.eventId,
    sequence: event.sequence,
    createdAt: event.createdAt,
  }

  switch (event.type) {
    case 'agent.narration':
      return {
        ...base,
        kind: 'narration',
        role: String(p.role ?? 'assistant'),
        text: String(p.text ?? event.label),
      }
    case 'agent.plan':
      return {
        ...base,
        kind: 'plan',
        plan: planFromPayload(p),
      }
    case 'agent.search':
      return {
        ...base,
        kind: 'search',
        query: String(p.query ?? event.label),
        url: p.url ? String(p.url) : null,
      }
    case 'agent.read':
      return {
        ...base,
        kind: 'read',
        url: String(p.url ?? ''),
        title: String(p.title ?? event.label),
      }
    case 'agent.summary':
      return {
        ...base,
        kind: 'summary',
        text: String(p.text ?? event.label),
        viewRef: p.viewRef ? String(p.viewRef) : null,
      }
    case 'agent.presentation':
      return {
        ...base,
        kind: 'presentation',
        action: String(p.action ?? 'action'),
        detail: String(p.detail ?? event.label),
      }
    case 'agent.verify.issue':
      return {
        ...base,
        kind: 'verify',
        text: String(p.text ?? event.label),
        slideIndex: p.slideIndex != null ? Number(p.slideIndex) : null,
      }
    default:
      return null
  }
}

function buildLegacyPlanItem(
  planSteps: AgentTimelineInput['planSteps'],
  sequence: number,
  input: AgentTimelineInput
): TimelineItem | null {
  if (!planSteps.length) return null
  const planId = 'plan-legacy'
  const steps: AgentPlanStepView[] = planSteps.map((s) => ({
    stepId: s.id,
    stepIndex: s.step_index,
    name: s.name,
    description: s.description,
    status: mapLegacyStepStatus(s.status),
  }))
  return {
    id: `legacy-plan-${sequence}`,
    kind: 'plan',
    sequence,
    plan: finalizePlan(
      {
        planId,
        title: `深入思考 · 总计：${steps.length} 项任务`,
        steps,
      },
      input
    ),
  }
}

function legacySupplementaryItems(
  events: AgentEvent[],
  input: AgentTimelineInput,
  seqStart: number
): TimelineItem[] {
  const items: TimelineItem[] = []
  let seq = seqStart

  if (input.evidence?.sources?.length) {
    for (const src of input.evidence.sources) {
      if (!src.source_url || src.title.includes('检索已跳过')) continue
      items.push({
        id: `legacy-read-${src.id}`,
        kind: 'read',
        sequence: ++seq,
        url: src.source_url,
        title: src.title,
      })
    }
  }

  if (
    input.streamMessage &&
    !isInternalStageLabel(input.streamMessage) &&
    !isGateOnlyStreamMessage(input.streamMessage) &&
    !items.some((i) => i.kind === 'narration')
  ) {
    items.push({
      id: 'legacy-stream-msg',
      kind: 'narration',
      sequence: ++seq,
      role: 'executor',
      text: input.streamMessage,
    })
  }

  for (const event of events) {
    if (AGENT_EVENT_TYPES.has(event.type) || event.type === 'clarify.trace') continue
    if (event.type === 'tool.started' || event.type === 'tool.completed') {
      const tool = String(event.publicPayload?.tool ?? event.publicPayload?.toolCategory ?? '')
      if (tool.toLowerCase().includes('search') || event.label.includes('检索')) {
        items.push({
          id: `legacy-search-${event.eventId}`,
          kind: 'search',
          sequence: ++seq,
          query: event.label || '联网检索',
          createdAt: event.createdAt,
        })
      }
    }
  }

  return items
}

function legacyItemsFromEvents(events: AgentEvent[], input: AgentTimelineInput): TimelineItem[] {
  const items: TimelineItem[] = []
  let seq = 0

  for (const event of events) {
    if (AGENT_EVENT_TYPES.has(event.type) || event.type === 'clarify.trace') continue

    if (event.type === 'stage.progress' || event.type === 'stage.started') {
      const msg = String(event.publicPayload?.message ?? event.label)
      if (msg && !isInternalStageLabel(msg)) {
        items.push({
          id: `legacy-narr-${event.eventId}`,
          kind: 'narration',
          sequence: ++seq,
          role: 'executor',
          text: msg,
          createdAt: event.createdAt,
        })
      }
    }

    if (event.type === 'tool.started' || event.type === 'tool.completed') {
      const tool = String(event.publicPayload?.tool ?? event.publicPayload?.toolCategory ?? '')
      if (tool.toLowerCase().includes('search') || event.label.includes('检索')) {
        items.push({
          id: `legacy-search-${event.eventId}`,
          kind: 'search',
          sequence: ++seq,
          query: event.label || '联网检索',
          createdAt: event.createdAt,
        })
      }
    }
  }

  if (!items.some((i) => i.kind === 'plan') && input.planSteps.length > 0) {
    const planItem = buildLegacyPlanItem(input.planSteps, ++seq, input)
    if (planItem) items.push(planItem)
  }

  if (input.evidence?.sources?.length && !items.some((i) => i.kind === 'read')) {
    for (const src of input.evidence.sources) {
      if (!src.source_url || src.title.includes('检索已跳过')) continue
      items.push({
        id: `legacy-read-${src.id}`,
        kind: 'read',
        sequence: ++seq,
        url: src.source_url,
        title: src.title,
      })
    }
  }

  if (
    input.streamMessage &&
    !isInternalStageLabel(input.streamMessage) &&
    !isGateOnlyStreamMessage(input.streamMessage) &&
    !items.some((i) => i.kind === 'narration')
  ) {
    items.push({
      id: 'legacy-stream-msg',
      kind: 'narration',
      sequence: ++seq,
      role: 'executor',
      text: input.streamMessage,
    })
  }

  return items
}

function appendSlideGenerationPlan(input: AgentTimelineInput, items: TimelineItem[]): TimelineItem[] {
  if (shouldExpandPlanWithPages(input.currentStage, resolvePageCount(input))) return items
  const stage = parseTaskStage(input.currentStage)
  if (!isSlideGenerationStage(stage) && !isGeneratingStage(stage)) return items
  if (items.some((i) => i.kind === 'plan' && i.plan.planId.includes('slides'))) return items

  const total =
    Number(input.snapshot?.stage_progress?.page_count) ||
    input.slides.length ||
    Object.keys(input.pageStatuses).length ||
    0
  if (total <= 0) return items

  const steps = Array.from({ length: total }, (_, i) => {
    const index = i + 1
    const st = input.pageStatuses[index] ?? 'waiting'
    let status: PlanStepStatus = 'pending'
    if (st === 'ready') status = 'completed'
    else if (st === 'failed') status = 'failed'
    else if (['planning', 'writing', 'asset', 'rendering', 'verifying'].includes(st)) status = 'running'
    return {
      stepId: `slide-step-${index}`,
      stepIndex: index,
      name: `制作第 ${index} 页`,
      status,
    }
  })

  return [
    ...items,
    {
      id: 'plan-slides-synth',
      kind: 'plan' as const,
      sequence: 9000,
      plan: {
        planId: `plan-slides`,
        title: `深入思考 · 总计：${total} 项任务`,
        steps,
      },
    },
  ]
}

function appendResearchWaitingNarration(input: AgentTimelineInput, items: TimelineItem[]): TimelineItem[] {
  const stage = parseTaskStage(input.currentStage)
  const waitingStages = new Set([
    'REQUIREMENT_CONFIRMED',
    'RESEARCH_PLANNED',
    'RESEARCHING',
  ])
  if (!waitingStages.has(stage)) return items
  if (items.some((i) => i.kind === 'plan')) return items
  if (items.some((i) => i.kind === 'narration')) return items

  return [
    ...items,
    {
      id: 'research-waiting',
      kind: 'narration' as const,
      sequence: 600,
      role: 'planner',
      text: '正在规划资料收集步骤，请稍候…',
    },
  ]
}

export function buildAgentTimeline(input: AgentTimelineInput): TimelineItem[] {
  const plans = new Map<string, AgentPlanView>()
  const nonPlanItems: TimelineItem[] = []

  const sorted = [...input.workflowEvents].sort((a, b) => a.sequence - b.sequence)

  for (const event of sorted) {
    if (event.type === 'agent.plan') {
      const plan = planFromPayload(event.publicPayload ?? {})
      plans.set(plan.planId, plan)
      continue
    }
    if (event.type === 'agent.plan.step') {
      applyPlanStepUpdate(plans, event.publicPayload ?? {})
      continue
    }
    const item = eventToTimelineItem(event)
    if (item && item.kind !== 'plan') {
      nonPlanItems.push(item)
    }
  }

  const planItems: TimelineItem[] = [...plans.values()].map((plan, idx) => ({
    id: `plan-${plan.planId}`,
    kind: 'plan' as const,
    sequence: 1000 + idx,
    plan: finalizePlan(plan, input),
  }))

  const hasAgentEvents = sorted.some((e) => AGENT_EVENT_TYPES.has(e.type))
  const legacyNarration = hasAgentEvents ? [] : legacyItemsFromEvents(sorted, input)
  const legacySupplement = hasAgentEvents ? [] : legacySupplementaryItems(sorted, input, 8000)

  const merged = [...nonPlanItems, ...planItems, ...legacyNarration, ...legacySupplement]
  merged.sort((a, b) => a.sequence - b.sequence)

  const seen = new Set<string>()
  let deduped = merged.filter((item) => {
    const key =
      item.kind === 'plan'
        ? `plan:${item.plan.planId}`
        : item.kind === 'narration'
          ? `narration:${item.text.slice(0, 48)}`
          : item.id
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })

  if (!hasAgentEvents && !deduped.some((i) => i.kind === 'plan') && input.planSteps.length > 0) {
    const planItem = buildLegacyPlanItem(input.planSteps, 8500, input)
    if (planItem) deduped = [...deduped, planItem]
  }

  const withWaiting = hasAgentEvents
    ? deduped
    : appendResearchWaitingNarration(input, deduped)

  return reorderTimelineItems(appendSlideGenerationPlan(input, withWaiting))
}
