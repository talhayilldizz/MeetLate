import { apiGet } from './client'

import type {
  Settings,
  ModelStatus,
} from '../types/dashboard'

export function getSettings() {
  return apiGet<Settings>('/settings')
}

export function getModelStatus() {
  return apiGet<ModelStatus>('/models/status')
}