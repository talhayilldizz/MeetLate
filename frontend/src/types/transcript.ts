export interface Transcript {
  id: number
  session_id: number
  direction: 'incoming' | 'outgoing'
  speaker_label: string | null
  original_text: string
  translated_text: string | null
  start_ms: number
  end_ms: number
  created_at: string
}