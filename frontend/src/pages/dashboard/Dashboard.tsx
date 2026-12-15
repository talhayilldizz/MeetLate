import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'

import {
  Server,
  BrainCircuit,
  Languages,
  ArrowLeftRight,
  ShieldCheck,
  Cpu,
  Video,
  CalendarDays,
  History,
  ArrowUpRight,
} from 'lucide-react'

import {
  getSettings,
  getModelStatus,
} from '../../api/dashboard'

import {
  getSessions,
  getActiveSession,
  startSession,
  stopSession,
} from '../../api/session'
import type { SessionStart } from '../../types/session'

import {
  getLanguageName,
  formatDate,
  formatDuration,
} from '../../utils/session'

import './dashboard.css'

export default function Dashboard() {
  const queryClient = useQueryClient()
  const settings = useQuery({
    queryKey: ['settings'],
    queryFn: getSettings,
    refetchInterval: 5000,
  })

  const models = useQuery({
    queryKey: ['models', 'status'],
    queryFn: getModelStatus,
    refetchInterval: 5000,
  })

  const sessions = useQuery({
    queryKey: ['sessions'],
    queryFn: getSessions,
    refetchInterval: 5000,
  })

  const activeSession = useQuery({
    queryKey: ['sessions', 'active'],
    queryFn: getActiveSession,
    refetchInterval: 5000,
  })

  const meetingAction = useMutation({
    mutationFn: (action: SessionStart | number) =>
      typeof action === 'number' ? stopSession(action) : startSession(action),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['sessions'] }),
  })

  const config = settings.isError
    ? undefined
    : settings.data

  const currentMeeting = activeSession.isError
    ? null
    : activeSession.data

  const backendStatus = settings.isPending
    ? 'Connecting'
    : settings.isError
      ? 'Disconnected'
      : 'Connected'

  const modelStatus = models.isPending
    ? 'Checking'
    : models.isError
      ? 'Unavailable'
      : models.data?.status ?? 'Unknown'

  function handleStart(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!config || !activeSession.isSuccess || currentMeeting ||
        modelStatus !== 'ready' || meetingAction.isPending) return

    const form = new FormData(event.currentTarget)
    const title = String(form.get('title') ?? '').trim()
    const source = form.get('language') === 'en' ? 'en' : 'tr'
    const saveTranscript = form.has('transcript')
    meetingAction.mutate({
      title: title || undefined,
      source_language: source,
      target_language: source === 'tr' ? 'en' : 'tr',
      save_transcript: saveTranscript ? 1 : 0,
      generate_report: saveTranscript && config.auto_generate_report ? 1 : 0,
    })
  }

  const recentMeetings = [...(sessions.data ?? [])]
    .sort(
      (a, b) =>
        new Date(b.started_at).getTime() -
        new Date(a.started_at).getTime()
    )
    .slice(0, 5)

  return (
    <div className="dashboard">

      {/* Page header */}

      <header className="page-header">
        <h2>Overview</h2>

        <p>
          Your local AI translation workspace.
        </p>
      </header>

      {/* System status */}

      <div className="dashboard-section-header">
        <h3>System status</h3>
      </div>

      <div className="dashboard-status-grid">

        <div className="dashboard-card">

          <div className="dashboard-card-icon">
            <Server size={22} />
          </div>

          <span className="dashboard-card-label">
            Backend connection
          </span>

          <div className="dashboard-status">
            <span
              className={`status-dot ${
                settings.isSuccess
                  ? 'online'
                  : settings.isPending
                    ? 'pending'
                    : 'offline'
              }`}
            />

            <strong>{backendStatus}</strong>
          </div>

          <p>Local FastAPI server</p>

        </div>

        <div className="dashboard-card">

          <div className="dashboard-card-icon">
            <BrainCircuit size={22} />
          </div>

          <span className="dashboard-card-label">
            AI models
          </span>

          <div className="dashboard-status">
            <span
              className={`status-dot ${
                modelStatus === 'ready'
                  ? 'online'
                  : models.isError || modelStatus === 'failed'
                    ? 'offline'
                    : 'pending'
              }`}
            />

            <strong className="capitalize">
              {modelStatus}
            </strong>
          </div>

          <p>Model preparation status</p>

        </div>

        <div className="dashboard-card">

          <div className="dashboard-card-icon">
            <Cpu size={22} />
          </div>

          <span className="dashboard-card-label">
            Translation model
          </span>

          <div className="dashboard-status">
            <strong>
              {config?.llm_model ?? '—'}
            </strong>
          </div>

          <p>Selected language model</p>

        </div>

      </div>

      {/* Meeting activity */}

      <div className="dashboard-section-header">
        <h3>Meeting activity</h3>
      </div>

      <div className="dashboard-meeting-grid">

        <div className="dashboard-card">

          <div className="dashboard-card-icon">
            <Video size={22} />
          </div>

          <span className="dashboard-card-label">
            Active meeting
          </span>

          {activeSession.isPending ? (

            <div className="dashboard-status">
              <strong>Checking...</strong>
            </div>

          ) : activeSession.isError ? (

            <>
              <div className="dashboard-status">
                <span className="status-dot offline" />
                <strong>Unavailable</strong>
              </div>

              <p>Could not retrieve meeting status.</p>
            </>

          ) : currentMeeting ? (

            <>
              <div className="dashboard-status">
                <span className="status-dot online" />

                <strong>
                  {currentMeeting.title}
                </strong>
              </div>

              <p>
                {getLanguageName(currentMeeting.source_language)}
                {' ↔ '}
                {getLanguageName(currentMeeting.target_language)}
              </p>

              <p className="meeting-start-time">
                Started {formatDate(currentMeeting.started_at)}
              </p>

              <p>Open Meetlate in Google Meet and select “Çeviriyi başlat”.</p>
              <button
                type="button"
                className="dashboard-meeting-button dashboard-meeting-button--end"
                disabled={meetingAction.isPending}
                onClick={() => meetingAction.mutate(currentMeeting.id)}
              >
                {meetingAction.isPending && typeof meetingAction.variables === 'number'
                  ? 'Ending…'
                  : 'End meeting'}
              </button>
            </>

          ) : (

            <>
              <div className="dashboard-status">
                <span className="status-dot inactive" />

                <strong>No active meeting</strong>
              </div>

              {config ? (
                <form className="dashboard-meeting-form" onSubmit={handleStart}>
                  <label>
                    Meeting title (optional)
                    <input name="title" maxLength={200} />
                  </label>
                  <label>
                    Your language → participant language
                    <select name="language" defaultValue={config.source_language === 'en' ? 'en' : 'tr'}>
                      <option value="tr">Turkish → English</option>
                      <option value="en">English → Turkish</option>
                    </select>
                  </label>
                  <label className="dashboard-meeting-transcript">
                    <input name="transcript" type="checkbox" defaultChecked={Boolean(config.save_transcript)} />
                    Save transcript locally
                  </label>
                  <button
                    className="dashboard-meeting-button"
                    disabled={meetingAction.isPending || modelStatus !== 'ready'}
                  >
                    {meetingAction.isPending && typeof meetingAction.variables !== 'number'
                      ? 'Starting…'
                      : 'Start meeting'}
                  </button>
                  {modelStatus !== 'ready' && <p>AI models must be ready to start a meeting.</p>}
                </form>
              ) : (
                <p>{settings.isPending ? 'Loading meeting settings…' : 'Could not load meeting settings.'}</p>
              )}
            </>

          )}

          {meetingAction.isError && (
            <p className="dashboard-meeting-error" role="alert">{meetingAction.error.message}</p>
          )}

        </div>

        <div className="dashboard-card">

          <div className="dashboard-card-icon">
            <CalendarDays size={22} />
          </div>

          <span className="dashboard-card-label">
            Total meetings
          </span>

          <div className="dashboard-status">
            <strong className="dashboard-meeting-count">
              {sessions.isError || sessions.isPending
                ? '—'
                : sessions.data?.length ?? 0}
            </strong>
          </div>

          <p>All recorded meeting sessions</p>

        </div>

      </div>

      {/* Translation configuration */}

      <div className="dashboard-section-header">
        <h3>Translation configuration</h3>
      </div>

      <div className="dashboard-card">

        <div className="dashboard-card-heading">

          <Languages size={20} />

          <h3>Meeting languages</h3>

          <Link
            to="/settings"
            className="dashboard-link"
          >
            Settings
            <ArrowUpRight size={15} />
          </Link>

        </div>

        <div className="dashboard-languages">

          <div className="dashboard-language">

            <span>Source language</span>

            <strong>
              {getLanguageName(config?.source_language)}
            </strong>

          </div>

          <ArrowLeftRight
            size={22}
            className="language-arrow"
          />

          <div className="dashboard-language">

            <span>Target language</span>

            <strong>
              {getLanguageName(config?.target_language)}
            </strong>

          </div>

        </div>

        <div className="dashboard-divider" />

        <div className="dashboard-setting-row">

          <span>Speech recognition model</span>

          <strong>
            {config?.stt_model ?? '—'}
          </strong>

        </div>

        <div className="dashboard-setting-row">

          <span>Save transcripts</span>

          <strong>
            {!config
              ? '—'
              : config.save_transcript
                ? 'Enabled'
                : 'Disabled'}
          </strong>

        </div>

        <div className="dashboard-setting-row">

          <span>Automatic meeting reports</span>

          <strong>
            {!config
              ? '—'
              : config.auto_generate_report
                ? 'Enabled'
                : 'Disabled'}
          </strong>

        </div>

      </div>

      {/* Recent meetings */}

      <div className="dashboard-section-header">
        <h3>Recent meetings</h3>
      </div>

      <div className="dashboard-card recent-meetings-card">

        <div className="recent-meetings-header">

          <div>
            <h3>Meeting history</h3>

            <p>Your latest meeting sessions.</p>
          </div>

          <Link
            to="/meetings"
            className="dashboard-link"
          >
            View all
            <ArrowUpRight size={15} />
          </Link>

        </div>

        {sessions.isPending ? (

          <div className="dashboard-empty">
            <History size={30} />
            <h3>Loading meetings...</h3>
          </div>

        ) : sessions.isError ? (

          <div className="dashboard-empty">
            <History size={30} />
            <h3>Could not load meetings</h3>
            <p>Check your backend connection.</p>
          </div>

        ) : recentMeetings.length === 0 ? (

          <div className="dashboard-empty">
            <History size={30} />
            <h3>No meetings yet</h3>
            <p>Your meeting history will appear here.</p>
          </div>

        ) : (

          <div className="dashboard-table-wrapper">

            <table className="dashboard-table">

              <thead>
                <tr>
                  <th>Meeting</th>
                  <th>Languages</th>
                  <th>Duration</th>
                  <th>Status</th>
                </tr>
              </thead>

              <tbody>

                {recentMeetings.map((meeting) => (

                  <tr key={meeting.id}>

                    <td>

                      <div className="meeting-table-title">

                        <div className="meeting-table-icon">
                          <Video size={17} />
                        </div>

                        <div>
                          <strong>{meeting.title}</strong>

                          <span>
                            {formatDate(meeting.started_at)}
                          </span>
                        </div>

                      </div>

                    </td>

                    <td>
                      {meeting.source_language.toUpperCase()}
                      {' ↔ '}
                      {meeting.target_language.toUpperCase()}
                    </td>

                    <td>
                      {formatDuration(meeting)}
                    </td>

                    <td>
                      <span
                        className={`meeting-status ${meeting.status}`}
                      >
                        {meeting.status}
                      </span>
                    </td>

                  </tr>

                ))}

              </tbody>

            </table>

          </div>

        )}

      </div>

      {/* Privacy */}

      <div className="dashboard-privacy">

        <ShieldCheck size={25} />

        <div>

          <h3>Private by design</h3>

          <p>
            Your conversations and AI processing
            stay on your device.
          </p>

        </div>

      </div>

    </div>
  )
}
