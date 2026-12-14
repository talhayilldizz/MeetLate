import { apiGet } from './client'
import type { Session } from '../types/session'

interface SessionListResponse {
  value: Session[]
  Count: number
}

export async function getSessions(): Promise<Session[]> {
  const response = await apiGet<Session[] | SessionListResponse>(
    '/sessions'
  )

  if (Array.isArray(response)) {
    return response
  }

  if (Array.isArray(response.value)) {
    return response.value
  }

  throw new Error('Invalid session list response')
}

export async function getActiveSession(): Promise<Session | null> {
  const response = await apiGet<Session | null | 'null'>(
    '/sessions/active'
  )

  return response === 'null' ? null : response
}