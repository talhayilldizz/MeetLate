export interface Settings {
  id: number
  source_language: string
  target_language: string
  llm_model: string
  stt_model: string
  save_transcript: number
  auto_generate_report: number
}

export interface ModelStatus {
  status?: string
}