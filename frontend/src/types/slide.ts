import type { VerifyStatus } from './task'

/** GET /api/tasks/{id}/slides — list item */
export interface SlideListItem {
  id: string
  index: number
  title: string
  html_code: string
  verify_status: VerifyStatus
  updated_at: string
}

/** GET /api/tasks/{id}/slides — response data */
export interface SlidesData {
  items: SlideListItem[]
  total: number
}

/** GET /api/tasks/{id}/slides/{index} — response data */
export interface SlideDetailData {
  id: string
  task_id: string
  index: number
  title: string
  html_code: string
  slide_plan: {
    layout_type: string
    content_blocks: Array<{ type: string; text: string }>
    visual_hints: string[]
  }
  assets: {
    images: unknown[]
    chart_config: unknown | null
    matched_files: unknown[]
  }
  verify_status: VerifyStatus
  created_at: string
  updated_at: string
}

/** POST /api/tasks/{id}/slides/{index}/regenerate — response data */
export interface SlideRegenerateData {
  index: number
  status: string
  ui_step: number
}
