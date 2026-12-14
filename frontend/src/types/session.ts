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