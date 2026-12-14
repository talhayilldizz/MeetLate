import { UserRound, ArrowDownUp } from 'lucide-react'

import type { Transcript } from '../types/transcript'
import type { Session } from '../types/session'

import { getLanguageName } from '../utils/session'

interface TranscriptMessageProps {
  transcript: Transcript
  session: Session
}

function formatTimestamp(milliseconds: number): string {
  const totalSeconds = Math.max(
    0,
    Math.floor(milliseconds / 1000)
  )

  const hours = Math.floor(totalSeconds / 3600)

  const minutes = String(
    Math.floor((totalSeconds % 3600) / 60)
  ).padStart(2, '0')

  const seconds = String(
    totalSeconds % 60
  ).padStart(2, '0')

  return hours > 0
    ? `${hours}:${minutes}:${seconds}`
    : `${minutes}:${seconds}`
}

export default function TranscriptMessage({
  transcript,
  session,
}: TranscriptMessageProps) {
  const outgoing = transcript.direction === 'outgoing'

  const sourceLanguage = outgoing
    ? session.source_language
    : session.target_language

  const targetLanguage = outgoing
    ? session.target_language
    : session.source_language

  return (
    <div
      className={`transcript-message-row ${
        outgoing ? 'outgoing' : 'incoming'
      }`}
    >
      <div className="transcript-message">

        <div className="transcript-message-header">

          <div className="transcript-speaker">
            <UserRound size={14} />

            <strong>
              {outgoing ? 'You' : 'Participant'}
            </strong>

            <span>
              · {getLanguageName(sourceLanguage)}
            </span>
          </div>

          <time>
            {formatTimestamp(transcript.start_ms)}
          </time>

        </div>

        <p className="transcript-original">
          {transcript.original_text}
        </p>

        <div className="transcript-message-divider" />

        <div className="transcript-translation-label">
          <ArrowDownUp size={13} />

          <span>
            Translation · {getLanguageName(targetLanguage)}
          </span>
        </div>

        <p className="transcript-translated">
          {transcript.translated_text ||
            'Translation unavailable'}
        </p>

      </div>
    </div>
  )
}