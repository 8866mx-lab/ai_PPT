/** Helpers for TaskStream scroll — avoid fighting user scroll position. */

export const STREAM_STICK_THRESHOLD_PX = 80

export function isNearStreamBottom(
  el: HTMLElement,
  threshold = STREAM_STICK_THRESHOLD_PX
): boolean {
  return el.scrollHeight - el.scrollTop - el.clientHeight <= threshold
}

export function scrollStreamToBottom(
  el: HTMLElement,
  programmaticScrollRef: { current: boolean }
): void {
  programmaticScrollRef.current = true
  el.scrollTop = el.scrollHeight
  requestAnimationFrame(() => {
    programmaticScrollRef.current = false
  })
}
