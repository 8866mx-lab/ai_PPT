import type { ApiResponse, SettingsData, SettingsSaveData, SettingsTestBody, SettingsTestData, SettingsUpdateBody } from '@/types'

let mockSettings: SettingsData & {
  llm_api_key?: string
  image_api_key?: string
  search_api_key?: string
} = {
  llm_provider: 'bailian',
  llm_base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
  llm_model: 'qwen-max',
  llm_api_key_set: true,
  image_provider: 'doubao',
  image_model: 'doubao-image-v1',
  image_api_key_set: true,
  search_api_key_set: true,
  llm_api_key: 'mock-key',
  image_api_key: 'mock-key',
  search_api_key: 'mock-key',
}

/** GET /api/settings */
export function mockGetSettings(): ApiResponse<SettingsData> {
  return {
    code: 200,
    message: 'success',
    data: {
      llm_provider: mockSettings.llm_provider,
      llm_base_url: mockSettings.llm_base_url,
      llm_model: mockSettings.llm_model,
      llm_api_key_set: mockSettings.llm_api_key_set,
      image_provider: mockSettings.image_provider,
      image_model: mockSettings.image_model,
      image_api_key_set: mockSettings.image_api_key_set,
      search_api_key_set: mockSettings.search_api_key_set,
    },
  }
}

/** PUT /api/settings */
export function mockSaveSettings(body: SettingsUpdateBody): ApiResponse<SettingsSaveData> {
  if (body.llm_provider) mockSettings.llm_provider = body.llm_provider
  if (body.llm_base_url) mockSettings.llm_base_url = body.llm_base_url
  if (body.llm_model) mockSettings.llm_model = body.llm_model
  if (body.llm_api_key) {
    mockSettings.llm_api_key = body.llm_api_key
    mockSettings.llm_api_key_set = true
  }
  if (body.image_provider) mockSettings.image_provider = body.image_provider
  if (body.image_model) mockSettings.image_model = body.image_model
  if (body.image_api_key) {
    mockSettings.image_api_key = body.image_api_key
    mockSettings.image_api_key_set = true
  }
  if (body.search_api_key) {
    mockSettings.search_api_key = body.search_api_key
    mockSettings.search_api_key_set = true
  }
  return { code: 200, message: 'success', data: { saved: true } }
}

/** POST /api/settings/test */
export function mockTestSettings(body: SettingsTestBody): ApiResponse<SettingsTestData> {
  const result: SettingsTestData = {}
  for (const target of body.targets) {
    if (target === 'llm') {
      result.llm = { ok: mockSettings.llm_api_key_set, message: mockSettings.llm_api_key_set ? '连接成功' : 'API Key 未配置' }
    }
    if (target === 'image') {
      result.image = { ok: mockSettings.image_api_key_set, message: mockSettings.image_api_key_set ? '连接成功' : 'API Key 未配置' }
    }
    if (target === 'search') {
      result.search = { ok: mockSettings.search_api_key_set, message: mockSettings.search_api_key_set ? '连接成功' : 'API Key 未配置' }
    }
  }
  return { code: 200, message: 'success', data: result }
}
