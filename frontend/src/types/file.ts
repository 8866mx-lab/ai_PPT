/** POST /api/tasks/{id}/files — response data */
export interface UploadedFileData {
  id: string
  task_id: string
  filename: string
  mime_type: string
  size_bytes: number
  file_path: string
  created_at: string
}
