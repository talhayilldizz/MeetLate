import { apiGet, apiPost, apiDelete } from './client'
import { updateSettings } from './settings'

import type {
  ModelInventoryItem,
  HardwareInfo,
  ModelDownload,
  ModelStatusResponse,
  ModelDeleteResponse,
} from '../types/model'


export function getModelInventory() {
  return apiGet<ModelInventoryItem[]>(
    '/models/inventory'
  )
}


export function getHardware() {
  return apiGet<HardwareInfo>(
    '/models/hardware'
  )
}


export function getModelStatus() {
  return apiGet<ModelStatusResponse>(
    '/models/status'
  )
}


export function getDownloads() {
  return apiGet<ModelDownload[]>(
    '/models/downloads'
  )
}


export function getDownload(downloadId: string) {
  return apiGet<ModelDownload>(
    `/models/downloads/${encodeURIComponent(downloadId)}`
  )
}


export function downloadModel(modelId: string) {
  return apiPost<ModelDownload>(
    '/models/downloads',
    {
      model_id: modelId,
    }
  )
}


export function cancelDownload(downloadId: string) {
  return apiDelete<ModelDownload>(
    `/models/downloads/${encodeURIComponent(downloadId)}`
  )
}


export function deleteModel(modelId: string) {
  return apiDelete<ModelDeleteResponse>(
    `/models/installed/${encodeURIComponent(modelId)}`
  )
}


export function selectModel(modelName: string) {
  return updateSettings({
    stt_model: modelName,
  })
}


export function preloadModels(force = false) {
  return apiPost<ModelStatusResponse>(
    `/models/preload?force=${force}`
  )
}