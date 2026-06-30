/**
 * Task types — status/stage definitions re-exported from shared/task_stages.json.
 */

export type {
  TaskStage,
  TaskStatus,
} from './taskStages.generated'

export {
  WORKFLOW_STAGES,
  CONTROL_STAGES,
  TASK_STAGES,
  LEGACY_STATUS_TO_STAGE,
  STAGE_TO_LEGACY_STATUS,
  parseTaskStage,
  legacyStatusForStage,
} from './taskStages.generated'

export type SceneType = 'work_report' | 'course_lecture' | 'general'

export type MessageRole = 'user' | 'assistant' | 'system'

export type VerifyStatus = 'pass' | 'fail' | 'pending'

export type PlanStepStatus = 'pending' | 'running' | 'done' | 'failed'

export type EvidenceType = 'web_search' | 'file_parse'

export type LLMProvider = 'bailian' | 'openai' | 'deepseek'

export type ImageProvider = 'doubao' | 'bailian'

/** UI step 1–6 */
export type UiStep = 1 | 2 | 3 | 4 | 5 | 6

export const UI_STEP_LABELS: Record<UiStep, string> = {
  1: '理解',
  2: '规划',
  3: '素材',
  4: '大纲',
  5: '生成',
  6: '完成',
}

/** GET /api/tasks — list item */
export interface TaskListItem {
  id: string
  title: string
  scene_type: SceneType
  status: import('./taskStages.generated').TaskStatus
  current_stage: import('./taskStages.generated').TaskStage
  ui_step: UiStep
  page_count: number
  slide_count: number
  created_at: string
  updated_at: string
}

/** POST /api/tasks — response data */
export interface TaskCreateData {
  id: string
  title: string
  scene_type: SceneType
  status: import('./taskStages.generated').TaskStatus
  current_stage: import('./taskStages.generated').TaskStage
  ui_step: UiStep
  page_count: number
  style: string
  audience: string
  created_at: string
  updated_at: string
}

/** GET /api/tasks/{task_id} — response data (includes workflow snapshot fields) */
export interface TaskDetailData {
  id: string
  title: string
  scene_type: SceneType
  status: import('./taskStages.generated').TaskStatus
  current_stage: import('./taskStages.generated').TaskStage
  ui_step: UiStep
  page_count: number
  style: string
  audience: string
  current_slide_index: number | null
  progress: number
  stage_progress: Record<string, unknown>
  brief_version: number
  outline_version: number
  theme_version: number
  deck_version: number
  active_run_id: string | null
  revision: number
  retry_count: number
  cancel_requested: boolean
  research_skipped: boolean
  last_error: Record<string, unknown> | null
  created_at: string
  updated_at: string
}

/** DELETE /api/tasks/{task_id} — response data */
export interface TaskDeleteData {
  deleted: boolean
}

/** Unified API response wrapper */
export interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

/** Paginated response */
export interface PaginatedData<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}
