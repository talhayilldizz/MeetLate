import { apiGet } from './client'
import type { Transcript } from '../types/transcript'

interface TranscriptListResponse {
  value: Transcript[]
  Count: number
}

export async function getTranscripts(
  sessionId: number
): Promise<Transcript[]> {
  const response = await apiGet<
    Transcript[] | TranscriptListResponse
  >(`/transcripts/session/${sessionId}`)

  if (Array.isArray(response)) {
    return response
  }

  if (Array.isArray(response?.value)) {
    return response.value
  }

  throw new Error('Invalid transcript response')
}