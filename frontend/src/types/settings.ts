import type { ImageProvider, LLMProvider } from './task'

/** GET /api/settings — response data */
export interface SettingsData {
  llm_provider: LLMProvider
  llm_base_url: string
  llm_model: string
  llm_api_key_set: boolean
  image_provider: ImageProvider
  image_model: string
  image_api_key_set: boolean
  search_api_key_set: boolean
}

/** PUT /api/settings — request body */
export interface SettingsUpdateBody {
  llm_provider?: LLMProvider
  llm_base_url?: string
  llm_model?: string
  llm_api_key?: string
  image_provider?: ImageProvider
  image_model?: string
  image_api_key?: string
  search_api_key?: string
}

/** PUT /api/settings — response data */
export interface SettingsSaveData {
  saved: boolean
}

/** POST /api/settings/test — request body */
export interface SettingsTestBody {
  targets: Array<'llm' | 'image' | 'search'>
}

/** POST /api/settings/test — response data */
export interface SettingsTestData {
  llm?: { ok: boolean; message: string }
  image?: { ok: boolean; message: string }
  search?: { ok: boolean; message: string }
}
