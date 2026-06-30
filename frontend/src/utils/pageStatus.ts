import type { SlideListItem } from '@/types'
import type { PageStatus, TaskSnapshotData } from '@/types/workflow'
import { parseTaskStage } from '@/types'

export function derivePageStatuses(
  snapshot: TaskSnapshotData | null,
  slides: SlideListItem[],
  totalPages: number,
  currentSlideIndex: number | null
): Record<number, PageStatus> {
  const result: Record<number, PageStatus> = {}
  const total = totalPages || slides.length || 0
  if (total <= 0) return result

  const stage = snapshot ? parseTaskStage(snapshot.current_stage) : 'INIT'
  const sp = snapshot?.stage_progress ?? {}
  const failedSlides = new Set<number>(
    Array.isArray(sp.failed_slides) ? (sp.failed_slides as number[]) : []
  )
  const slideByIndex = new Map(slides.map((s) => [s.index, s]))
  const activeIndex = currentSlideIndex ?? (typeof sp.current_slide_index === 'number' ? sp.current_slide_index : null)

  for (let i = 1; i <= total; i++) {
    const slide = slideByIndex.get(i)
    if (failedSlides.has(i)) {
      result[i] = 'failed'
      continue
    }
    if (slide?.verify_status === 'pass' || (slide?.html_code && slide.html_code.length > 0)) {
      result[i] = 'ready'
      continue
    }
    if (slide?.verify_status === 'fail') {
      result[i] = 'failed'
      continue
    }

    if (activeIndex === i) {
      if (stage === 'SLIDE_PLANNING') result[i] = 'planning'
      else if (stage === 'CONTENT_GENERATING') result[i] = 'writing'
      else if (stage === 'ASSET_GENERATING') result[i] = 'asset'
      else if (stage === 'HTML_RENDERING') result[i] = 'rendering'
      else if (stage === 'VERIFYING') result[i] = 'verifying'
      else result[i] = 'planning'
      continue
    }

    const readyCount = slides.filter(
      (s) => s.verify_status === 'pass' || (s.html_code && s.html_code.length > 0)
    ).length
    if (i <= readyCount + 1 && isGenerationActive(stage)) {
      result[i] = i === readyCount + 1 ? 'planning' : 'ready'
    } else {
      result[i] = 'waiting'
    }
  }

  return result
}

function isGenerationActive(stage: string): boolean {
  return [
    'SLIDE_PLANNING',
    'CONTENT_GENERATING',
    'ASSET_GENERATING',
    'HTML_RENDERING',
    'VERIFYING',
  ].includes(stage)
}

export const PAGE_STATUS_LABELS: Record<PageStatus, string> = {
  waiting: '等待',
  planning: '规划',
  writing: '撰写',
  asset: '配图',
  rendering: '渲染',
  verifying: '检查',
  ready: '就绪',
  failed: '失败',
}
