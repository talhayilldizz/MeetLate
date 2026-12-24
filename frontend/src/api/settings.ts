import { apiPatch } from './client'
import type { SettingsUpdate } from '../types/settings'

export function updateSettings(data: Partial<SettingsUpdate>) {
  return apiPatch('/settings', data)
}
