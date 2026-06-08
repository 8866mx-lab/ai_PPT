import type { ApiResponse, UploadedFileData } from '@/types'
import { findTask } from './tasks'
import { generateFileId, getRuntime, nowIso } from './store'

const ALLOWED_TYPES = [
  'application/pdf',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'text/plain',
]

function isAllowedMime(mime: string): boolean {
  if (ALLOWED_TYPES.includes(mime)) return true
  if (mime.startsWith('image/')) return true
  return false
}

/** GET /api/tasks/{task_id}/files */
export function mockGetFiles(taskId: string): ApiResponse<{ items: UploadedFileData[] }> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: { items: [] } }
  }
  const runtime = getRuntime(taskId)
  return { code: 200, message: 'success', data: { items: [...runtime.files] } }
}

/** POST /api/tasks/{task_id}/files */
export function mockUploadFile(taskId: string, file: File): ApiResponse<UploadedFileData> {
  const task = findTask(taskId)
  if (!task) {
    return { code: 404, message: '任务不存在', data: null as unknown as UploadedFileData }
  }

  if (!isAllowedMime(file.type)) {
    return { code: 400, message: '不支持的文件类型', data: null as unknown as UploadedFileData }
  }

  const runtime = getRuntime(taskId)
  if (runtime.files.length >= 5) {
    return { code: 400, message: '单任务最多上传 5 个文件', data: null as unknown as UploadedFileData }
  }

  const uploaded: UploadedFileData = {
    id: generateFileId(),
    task_id: taskId,
    filename: file.name,
    mime_type: file.type || 'application/octet-stream',
    size_bytes: file.size,
    file_path: `uploads/${taskId}/${file.name}`,
    created_at: nowIso(),
  }
  runtime.files.push(uploaded)

  return { code: 200, message: 'success', data: uploaded }
}
