import { describe, expect, it } from 'vitest'
import { isNearStreamBottom } from '@/utils/streamScroll'

describe('streamScroll', () => {
  it('detects when scroll position is near bottom', () => {
    const el = {
      scrollHeight: 1000,
      scrollTop: 850,
      clientHeight: 100,
    } as HTMLElement
    expect(isNearStreamBottom(el)).toBe(true)
    expect(isNearStreamBottom({ ...el, scrollTop: 100 } as HTMLElement)).toBe(false)
  })
})
