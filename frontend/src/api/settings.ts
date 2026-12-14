import { apiPatch } from './client'
import type { SettingsUpdate } from '../types/settings'

export function updateSettings(data: SettingsUpdate) {
  return apiPatch('/settings', data)
}