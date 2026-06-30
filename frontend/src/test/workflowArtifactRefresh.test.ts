import { describe, expect, it } from 'vitest'
import {
  createArtifactRefreshScheduler,
  planStepsEqual,
  workflowArtifactsEqual,
} from '@/utils/workflowArtifactRefresh'

describe('workflowArtifactRefresh', () => {
  it('detects unchanged plan steps', () => {
    const steps = [{ id: '1', step_index: 1, name: 'a', description: '', status: 'running' }]
    expect(planStepsEqual(steps, [...steps])).toBe(true)
    expect(planStepsEqual(steps, [{ ...steps[0], status: 'done' }])).toBe(false)
  })

  it('skips store update when artifacts are equal', () => {
    const prev = { planSteps: [], evidence: null, outlinePages: [] }
    expect(workflowArtifactsEqual(prev, { ...prev })).toBe(true)
  })

  it('debounces scheduled refresh', async () => {
    vi.useFakeTimers()
    const calls: string[] = []
    const scheduler = createArtifactRefreshScheduler(async (taskId) => {
      calls.push(taskId)
    })
    scheduler.schedule('t1')
    scheduler.schedule('t1')
    expect(calls).toEqual([])
    vi.advanceTimersByTime(400)
    await Promise.resolve()
    expect(calls).toEqual(['t1'])
    vi.useRealTimers()
  })

  it('immediate refresh bypasses debounce', async () => {
    const calls: string[] = []
    const scheduler = createArtifactRefreshScheduler(async (taskId) => {
      calls.push(taskId)
    })
    scheduler.schedule('t2', { immediate: true })
    await Promise.resolve()
    expect(calls).toEqual(['t2'])
  })
})
