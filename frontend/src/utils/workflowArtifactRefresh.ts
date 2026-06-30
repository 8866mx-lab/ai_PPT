import type { EvidenceData, OutlinePage, PlanStep } from '@/types'

export const ARTIFACT_REFRESH_DEBOUNCE_MS = 400

export function planStepsEqual(a: PlanStep[], b: PlanStep[]): boolean {
  if (a.length !== b.length) return false
  return a.every(
    (step, i) =>
      step.id === b[i].id &&
      step.status === b[i].status &&
      step.step_index === b[i].step_index &&
      step.name === b[i].name
  )
}

export function outlinePagesEqual(a: OutlinePage[], b: OutlinePage[]): boolean {
  if (a.length !== b.length) return false
  return a.every(
    (page, i) =>
      page.id === b[i].id &&
      page.title === b[i].title &&
      page.index === b[i].index &&
      page.bullet_points.length === b[i].bullet_points.length
  )
}

export function evidenceEqual(a: EvidenceData | null, b: EvidenceData | null): boolean {
  if (a === b) return true
  if (!a || !b) return false
  const sa = a.sources ?? []
  const sb = b.sources ?? []
  if (sa.length !== sb.length) return false
  return sa.every((src, i) => src.id === sb[i].id && src.title === sb[i].title)
}

export function workflowArtifactsEqual(
  prev: {
    planSteps: PlanStep[]
    evidence: EvidenceData | null
    outlinePages: OutlinePage[]
  },
  next: {
    planSteps: PlanStep[]
    evidence: EvidenceData | null
    outlinePages: OutlinePage[]
  }
): boolean {
  return (
    planStepsEqual(prev.planSteps, next.planSteps) &&
    evidenceEqual(prev.evidence, next.evidence) &&
    outlinePagesEqual(prev.outlinePages, next.outlinePages)
  )
}

export type ArtifactRefreshScheduler = {
  schedule: (taskId: string, options?: { immediate?: boolean }) => void
  cancel: () => void
}

export function createArtifactRefreshScheduler(
  refreshFn: (taskId: string) => Promise<void>
): ArtifactRefreshScheduler {
  let timer: ReturnType<typeof setTimeout> | null = null
  let pendingTaskId: string | null = null

  const flush = () => {
    timer = null
    const taskId = pendingTaskId
    pendingTaskId = null
    if (taskId) void refreshFn(taskId)
  }

  return {
    schedule(taskId: string, options?: { immediate?: boolean }) {
      pendingTaskId = taskId
      if (options?.immediate) {
        if (timer) clearTimeout(timer)
        timer = null
        pendingTaskId = null
        void refreshFn(taskId)
        return
      }
      if (timer) return
      timer = setTimeout(flush, ARTIFACT_REFRESH_DEBOUNCE_MS)
    },
    cancel() {
      if (timer) clearTimeout(timer)
      timer = null
      pendingTaskId = null
    },
  }
}
