import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import {
  Search,
  Video,
  FileText,
  Languages,
  ShieldCheck,
  RefreshCw,
  MessageSquare,
  Copy,
  Check,
} from 'lucide-react'

import { getSessions } from '../../api/session'
import { getTranscripts } from '../../api/transcripts'

import {
  formatDate,
  formatDuration,
  getLanguageName,
} from '../../utils/session'

import TranscriptMessage from '../../components/TranscriptMessage'

import './transcripts.css'

export default function Transcripts() {
  const [search, setSearch] = useState('')

  const [selectedId, setSelectedId] =
    useState<number | null>(null)

  const [copiedId, setCopiedId] =
    useState<number | null>(null)

  const [copyError, setCopyError] = useState('')

  const sessions = useQuery({
    queryKey: ['sessions'],
    queryFn: getSessions,
    refetchInterval: 5000,
  })

  const meetings = (sessions.data ?? [])
    .filter((meeting) => Boolean(meeting.save_transcript))
    .sort(
      (a, b) =>
        new Date(b.started_at).getTime() -
        new Date(a.started_at).getTime()
    )

  const filteredMeetings = meetings.filter((meeting) =>
    meeting.title
      .toLocaleLowerCase()
      .includes(search.trim().toLocaleLowerCase())
  )

  const selectedMeeting =
    meetings.find((meeting) => meeting.id === selectedId) ??
    filteredMeetings[0] ??
    null

  const sessionId = selectedMeeting?.id ?? null

  const transcripts = useQuery({
    queryKey: ['transcripts', sessionId],

    queryFn: () => {
      if (sessionId === null) {
        throw new Error('No meeting selected')
      }

      return getTranscripts(sessionId)
    },

    enabled: sessionId !== null && sessions.isSuccess,

    refetchInterval:
      selectedMeeting?.status === 'active'
        ? 3000
        : false,
  })

  const messages = [...(transcripts.data ?? [])].sort(
    (a, b) => a.start_ms - b.start_ms || a.id - b.id
  )

  async function copyTranscript() {
    if (
      !selectedMeeting ||
      !transcripts.isSuccess ||
      messages.length === 0
    ) {
      return
    }

    const text = messages
      .map((message) => {
        const speaker =
          message.direction === 'outgoing'
            ? 'You'
            : 'Participant'

        return [
          speaker,
          `Original: ${message.original_text}`,
          `Translation: ${message.translated_text ?? ''}`,
        ].join('\n')
      })
      .join('\n\n')

    try {
      await navigator.clipboard.writeText(text)

      setCopiedId(selectedMeeting.id)
      setCopyError('')
    } catch {
      setCopyError('Could not copy the transcript.')
    }
  }

  function selectMeeting(id: number) {
    setSelectedId(id)
    setCopiedId(null)
    setCopyError('')
  }

  return (
    <div className="transcripts-page">

      <header className="page-header">
        <h2>Transcripts</h2>

        <p>
          Explore your recorded conversations and translations.
        </p>
      </header>

      <div className="transcripts-layout">

        {/* Meeting list */}

        <aside className="transcripts-sidebar">

          <div className="transcripts-sidebar-header">
            <h3>Meetings</h3>

            <span>
              {sessions.isSuccess
                ? `${meetings.length} sessions`
                : 'Recorded sessions'}
            </span>
          </div>

          <div className="transcripts-search">

            <Search size={17} />

            <input
              type="search"
              aria-label="Search meetings"
              placeholder="Search meetings..."
              value={search}
              onChange={(event) =>
                setSearch(event.target.value)
              }
            />

          </div>

          <div className="transcripts-meeting-list">

            {sessions.isPending ? (

              <p className="transcripts-list-message">
                Loading meetings...
              </p>

            ) : sessions.isError ? (

              <p className="transcripts-list-message">
                Could not load meetings.
              </p>

            ) : filteredMeetings.length === 0 ? (

              <p className="transcripts-list-message">
                No matching recorded sessions.
              </p>

            ) : (

              filteredMeetings.map((meeting) => (

                <button
                  key={meeting.id}
                  type="button"
                  className={`transcripts-meeting-item ${
                    sessionId === meeting.id ? 'selected' : ''
                  }`}
                  aria-pressed={sessionId === meeting.id}
                  onClick={() => selectMeeting(meeting.id)}
                >

                  <div className="transcripts-meeting-icon">
                    <Video size={17} />
                  </div>

                  <div className="transcripts-meeting-info">

                    <strong>{meeting.title}</strong>

                    <span>
                      {formatDate(meeting.started_at)}
                    </span>

                    <div className="transcripts-meeting-meta">

                      <span>
                        {meeting.source_language.toUpperCase()}
                        {' ↔ '}
                        {meeting.target_language.toUpperCase()}
                      </span>

                      <span>
                        {formatDuration(meeting)}
                      </span>

                    </div>

                  </div>

                </button>

              ))

            )}

          </div>

        </aside>

        {/* Conversation */}

        <section className="transcripts-conversation">

          {!selectedMeeting || sessions.isError ? (

            <div className="transcripts-empty">
              <MessageSquare size={40} />

              <h3>
                {sessions.isError
                  ? 'Could not load meetings'
                  : 'Select a meeting'}
              </h3>

              <p>
                Choose a recorded meeting to view its transcript.
              </p>
            </div>

          ) : (

            <>

              <div className="transcripts-conversation-header">

                <div className="transcripts-conversation-icon">
                  <Video size={22} />
                </div>

                <div className="transcripts-conversation-title">

                  <h3>{selectedMeeting.title}</h3>

                  <p>
                    {formatDate(selectedMeeting.started_at)}
                  </p>

                  <div className="transcripts-conversation-meta">

                    <Languages size={14} />

                    <span>
                      {getLanguageName(
                        selectedMeeting.source_language
                      )}

                      {' ↔ '}

                      {getLanguageName(
                        selectedMeeting.target_language
                      )}
                    </span>

                  </div>

                </div>

                <button
                  type="button"
                  className="transcripts-action-button"
                  aria-label="Refresh transcript"
                  title="Refresh transcript"
                  disabled={transcripts.isFetching}
                  onClick={() => void transcripts.refetch()}
                >
                  <RefreshCw size={17} />
                </button>

                <button
                  type="button"
                  className="transcripts-action-button"
                  aria-label="Copy transcript"
                  title="Copy transcript"
                  disabled={
                    !transcripts.isSuccess ||
                    messages.length === 0
                  }
                  onClick={() => void copyTranscript()}
                >
                  {copiedId === sessionId
                    ? <Check size={17} />
                    : <Copy size={17} />}
                </button>

              </div>

              <div className="transcripts-toolbar">

                <div>
                  <FileText size={15} />

                  <span>
                    {transcripts.isSuccess
                      ? `${messages.length} speech segments`
                      : 'Conversation'}
                  </span>
                </div>

                <span className="transcripts-session-status">
                  {selectedMeeting.status}
                </span>

              </div>

              {copyError && (
                <p className="transcripts-error" role="alert">
                  {copyError}
                </p>
              )}

              <div
                key={sessionId}
                className="transcripts-messages"
              >

                {transcripts.isPending ? (

                  <div className="transcripts-empty">
                    <MessageSquare size={36} />
                    <h3>Loading transcript...</h3>
                  </div>

                ) : transcripts.isError ? (

                  <div className="transcripts-empty">

                    <MessageSquare size={36} />

                    <h3>Could not load transcript</h3>

                    <p>{transcripts.error.message}</p>

                  </div>

                ) : messages.length === 0 ? (

                  <div className="transcripts-empty">

                    <FileText size={36} />

                    <h3>No transcript available</h3>

                    <p>
                      No speech segments have been saved
                      for this meeting.
                    </p>

                  </div>

                ) : (

                  messages.map((message) => (

                    <TranscriptMessage
                      key={message.id}
                      transcript={message}
                      session={selectedMeeting}
                    />

                  ))

                )}

              </div>

              <div className="transcripts-footer">

                <ShieldCheck size={17} />

                <span>
                  Conversations are stored locally on your device.
                </span>

              </div>

            </>

          )}

        </section>

      </div>

    </div>
  )
}
