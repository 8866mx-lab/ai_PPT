import type { ApiResponse, SlideDetailData, SlideRegenerateData, SlidesData } from '@/types'
import { buildSlideItems } from './data'
import { findTask } from './tasks'
import { getRuntime } from './store'

/** GET /api/tasks/{task_id}/slides */
export function mockGetSlides(taskId: string): ApiResponse<SlidesData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as SlidesData }
  }
  const runtime = getRuntime(taskId)
  return {
    code: 200,
    message: 'success',
    data: {
      items: runtime.slides.map((s) => ({
        id: s.id,
        index: s.index,
        title: s.title,
        html_code: s.html_code,
        verify_status: s.verify_status,
        updated_at: s.updated_at,
      })),
      total: task.page_count,
    },
  }
}

/** GET /api/tasks/{task_id}/slides/{index} */
export function mockGetSlide(taskId: string, index: number): ApiResponse<SlideDetailData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as SlideDetailData }
  }
  const runtime = getRuntime(taskId)
  const slide = runtime.slides.find((s) => s.index === index)
  if (!slide) {
    return { code: 404, message: '幻灯片不存在', data: null as unknown as SlideDetailData }
  }
  return {
    code: 200,
    message: 'success',
    data: {
      id: slide.id,
      task_id: taskId,
      index: slide.index,
      title: slide.title,
      html_code: slide.html_code,
      slide_plan: {
        layout_type: slide.index === 1 ? 'cover' : 'content',
        content_blocks: [{ type: 'title', text: slide.title }],
        visual_hints: ['简洁专业'],
      },
      assets: { images: [], chart_config: null, matched_files: [] },
      verify_status: slide.verify_status,
      created_at: slide.updated_at,
      updated_at: slide.updated_at,
    },
  }
}

/** POST /api/tasks/{task_id}/slides/{index}/regenerate */
export function mockRegenerateSlide(
  taskId: string,
  index: number,
  _instruction: string
): ApiResponse<SlideRegenerateData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as SlideRegenerateData }
  }
  return {
    code: 200,
    message: 'success',
    data: { index, status: 'regenerating', ui_step: 5 },
  }
}

export function addSlideToRuntime(taskId: string, index: number): void {
  const task = findTask(taskId)
  if (!task) return
  const runtime = getRuntime(taskId)
  const allSlides = buildSlideItems(taskId, task.page_count)
  const slide = allSlides[index - 1]
  if (!slide) return
  const existing = runtime.slides.findIndex((s) => s.index === index)
  if (existing >= 0) {
    runtime.slides[existing] = slide
  } else {
    runtime.slides.push(slide)
    runtime.slides.sort((a, b) => a.index - b.index)
  }
}
