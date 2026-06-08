import api from './api'
import { mockGetSettings, mockSaveSettings, mockTestSettings } from '@/mocks'
import type {
  ApiResponse,
  SettingsData,
  SettingsSaveData,
  SettingsTestBody,
  SettingsTestData,
  SettingsUpdateBody,
} from '@/types'

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'

export async function getSettings(): Promise<ApiResponse<SettingsData>> {
  if (USE_MOCK) return mockGetSettings()
  const res = await api.get<ApiResponse<SettingsData>>('/settings')
  return res.data
}

export async function saveSettings(
  body: SettingsUpdateBody
): Promise<ApiResponse<SettingsSaveData>> {
  if (USE_MOCK) return mockSaveSettings(body)
  const res = await api.put<ApiResponse<SettingsSaveData>>('/settings', body)
  return res.data
}

export async function testSettings(
  body: SettingsTestBody
): Promise<ApiResponse<SettingsTestData>> {
  if (USE_MOCK) return mockTestSettings(body)
  const res = await api.post<ApiResponse<SettingsTestData>>('/settings/test', body)
  return res.data
}
