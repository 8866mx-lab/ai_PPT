import type { EvidenceType } from './task'

/** GET /api/tasks/{id}/evidence — summary point */
export interface EvidenceSummaryPoint {
  text: string
  source: string
  confidence: number
}

/** GET /api/tasks/{id}/evidence — source item */
export interface EvidenceSource {
  id: string
  type: EvidenceType
  title: string
  summary: string
  source_url: string | null
  file_path: string | null
}

/** GET /api/tasks/{id}/evidence — response data */
export interface EvidenceData {
  summary_points: EvidenceSummaryPoint[]
  sources: EvidenceSource[]
}
