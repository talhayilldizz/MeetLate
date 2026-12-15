export interface Session {
  id: number
  title: string
  source_language: string
  target_language: string
  started_at: string
  ended_at: string | null
  status: string
  save_transcript: number
  generate_report: number
}

export interface SessionStart {
  title?: string
  source_language: 'tr' | 'en'
  target_language: 'tr' | 'en'
  save_transcript: 0 | 1
  generate_report: 0 | 1
}
