export interface SettingsUpdate {
  source_language: string
  target_language: string
  save_transcript: number
  auto_generate_report: number
  stt_model?: string
  llm_model?: string
}