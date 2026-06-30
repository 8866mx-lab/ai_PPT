import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, act } from '@testing-library/react'
import { CLARIFY_AUTO_SUBMIT_MS, useClarifyAutoSubmit } from '@/hooks/useClarifyAutoSubmit'

describe('useClarifyAutoSubmit', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('counts down and fires once at zero', () => {
    const onAutoSubmit = vi.fn()
    const { result } = renderHook(() =>
      useClarifyAutoSubmit({ enabled: true, submitting: false, onAutoSubmit })
    )

    expect(result.current).toBe(15)

    act(() => {
      vi.advanceTimersByTime(CLARIFY_AUTO_SUBMIT_MS)
    })

    expect(onAutoSubmit).toHaveBeenCalledTimes(1)
    expect(result.current).toBe(0)
  })

  it('does not fire when disabled', () => {
    const onAutoSubmit = vi.fn()
    renderHook(() =>
      useClarifyAutoSubmit({ enabled: false, submitting: false, onAutoSubmit })
    )

    act(() => {
      vi.advanceTimersByTime(CLARIFY_AUTO_SUBMIT_MS + 1000)
    })

    expect(onAutoSubmit).not.toHaveBeenCalled()
  })
})
