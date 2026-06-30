import type { TaskDetailData } from '@/types'
import type { TaskSnapshotData } from '@/types/workflow'
import { parseTaskStage } from '@/types'

export function snapshotToTaskPatch(snapshot: TaskSnapshotData): Partial<TaskDetailData> & { id: string } {
  return {
    id: snapshot.task_id,
    status: snapshot.status as TaskDetailData['status'],
    current_stage: parseTaskStage(snapshot.current_stage),
    ui_step: snapshot.ui_step as TaskDetailData['ui_step'],
    progress: snapshot.progress,
    stage_progress: snapshot.stage_progress,
    brief_version: snapshot.brief_version,
    outline_version: snapshot.outline_version,
    theme_version: snapshot.theme_version,
    deck_version: snapshot.deck_version,
    active_run_id: snapshot.active_run_id,
    revision: snapshot.revision,
    retry_count: snapshot.retry_count,
    cancel_requested: snapshot.cancel_requested,
    research_skipped: snapshot.research_skipped,
    last_error: snapshot.last_error,
    updated_at: snapshot.updated_at,
  }
}

export function mergeTaskDetail(
  existing: TaskDetailData | null,
  snapshot: TaskSnapshotData
): TaskDetailData | null {
  const patch = snapshotToTaskPatch(snapshot)
  if (!existing) {
    return {
      title: '',
      scene_type: 'general',
      page_count: 0,
      style: '',
      audience: '',
      current_slide_index: null,
      created_at: snapshot.created_at,
      ...patch,
    } as TaskDetailData
  }
  return { ...existing, ...patch }
}
