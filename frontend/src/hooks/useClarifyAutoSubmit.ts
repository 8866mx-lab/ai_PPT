import { useEffect, useRef, useState } from 'react'

export const CLARIFY_AUTO_SUBMIT_MS = 15_000

export function useClarifyAutoSubmit(options: {
  enabled: boolean
  submitting: boolean
  onAutoSubmit: () => void
}): number {
  const { enabled, submitting, onAutoSubmit } = options
  const [remainingSec, setRemainingSec] = useState(Math.ceil(CLARIFY_AUTO_SUBMIT_MS / 1000))
  const firedRef = useRef(false)
  const onAutoSubmitRef = useRef(onAutoSubmit)
  onAutoSubmitRef.current = onAutoSubmit

  useEffect(() => {
    firedRef.current = false
    setRemainingSec(Math.ceil(CLARIFY_AUTO_SUBMIT_MS / 1000))
  }, [enabled])

  useEffect(() => {
    if (!enabled || submitting) return

    const deadline = Date.now() + CLARIFY_AUTO_SUBMIT_MS
    const tick = () => {
      const left = Math.max(0, Math.ceil((deadline - Date.now()) / 1000))
      setRemainingSec(left)
      if (left <= 0 && !firedRef.current) {
        firedRef.current = true
        onAutoSubmitRef.current()
      }
    }

    tick()
    const id = window.setInterval(tick, 250)
    return () => window.clearInterval(id)
  }, [enabled, submitting])

  return remainingSec
}
