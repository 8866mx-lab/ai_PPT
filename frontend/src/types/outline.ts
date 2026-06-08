/** GET/PUT /api/tasks/{id}/outline — page item */
export interface OutlinePage {
  id: string
  index: number
  title: string
  bullet_points: string[]
  sort_order: number
}

/** GET /api/tasks/{id}/outline — response data */
export interface OutlineData {
  pages: OutlinePage[]
}

/** PUT /api/tasks/{id}/outline — response data */
export interface OutlineUpdateData {
  updated: boolean
}

/** POST /api/tasks/{id}/outline/confirm — response data */
export interface OutlineConfirmData {
  status: string
  ui_step: number
  confirmed_at: string
}
