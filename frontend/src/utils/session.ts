import type { Session } from '../types/session'

const languageNames: Record<string, string> = {
  tr: 'Turkish',
  en: 'English',
}

export function getLanguageName(code?: string): string {
  if (!code) return '—'

  return languageNames[code] ?? code.toUpperCase()
}

export function formatDate(value: string): string {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return '—'
  }

  return date.toLocaleString('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatDuration(session: Session): string {
  if (!session.ended_at) {
    return session.status === 'active'
      ? 'In progress'
      : '—'
  }

  const start = new Date(session.started_at).getTime()
  const end = new Date(session.ended_at).getTime()

  if (!Number.isFinite(start) || !Number.isFinite(end) || end < start) {
    return '—'
  }

  const totalSeconds = Math.floor((end - start) / 1000)

  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const seconds = totalSeconds % 60

  if (hours > 0) {
    return `${hours}h ${minutes}m`
  }

  if (minutes > 0) {
    return `${minutes}m ${seconds}s`
  }

  return `${seconds}s`
}