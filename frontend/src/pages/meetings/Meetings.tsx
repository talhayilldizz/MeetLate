import { Fragment, useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import {
  CalendarDays,
  CheckCircle2,
  Video,
  Search,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  History,
  RefreshCw,
  FileText,
  Clock,
  Languages,
} from 'lucide-react'

import { getSessions } from '../../api/session'

import {
  formatDate,
  formatDuration,
  getLanguageName,
} from '../../utils/session'

import './meetings.css'

const PAGE_SIZE = 10

function getLocalDate(value: string): string {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return ''

  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')

  return `${year}-${month}-${day}`
}

export default function Meetings() {
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('all')
  const [date, setDate] = useState('')
  const [page, setPage] = useState(1)
  const [expandedId, setExpandedId] =
    useState<number | null>(null)

  const sessions = useQuery({
    queryKey: ['sessions'],
    queryFn: getSessions,
    refetchInterval: 5000,
  })

  const meetings = sessions.data ?? []

  const completedCount = meetings.filter(
    (meeting) => meeting.status === 'completed'
  ).length

  const activeCount = meetings.filter(
    (meeting) => meeting.status === 'active'
  ).length

  const filteredMeetings = meetings
    .filter((meeting) => {
      const matchesSearch = meeting.title
        .toLocaleLowerCase()
        .includes(search.trim().toLocaleLowerCase())

      const matchesStatus =
        status === 'all' || meeting.status === status

      const matchesDate =
        !date || getLocalDate(meeting.started_at) === date

      return matchesSearch && matchesStatus && matchesDate
    })
    .sort(
      (a, b) =>
        new Date(b.started_at).getTime() -
        new Date(a.started_at).getTime()
    )

  const totalPages = Math.max(
    1,
    Math.ceil(filteredMeetings.length / PAGE_SIZE)
  )

  const currentPage = Math.min(page, totalPages)
  const startIndex = (currentPage - 1) * PAGE_SIZE

  const visibleMeetings = filteredMeetings.slice(
    startIndex,
    startIndex + PAGE_SIZE
  )

  const hasData = !sessions.isPending && !sessions.isError

  function resetFilters() {
    setSearch('')
    setStatus('all')
    setDate('')
    setPage(1)
    setExpandedId(null)
  }

  function toggleDetails(id: number) {
    setExpandedId((previous) =>
      previous === id ? null : id
    )
  }

  return (
    <div className="meetings-page">

      <header className="page-header meetings-page-header">

        <div>
          <h2>Meetings</h2>
          <p>Manage your local meeting history.</p>
        </div>

        <button
          type="button"
          className="meetings-button"
          disabled={sessions.isFetching}
          onClick={() => void sessions.refetch()}
        >
          <RefreshCw
            size={16}
            className={
              sessions.isFetching ? 'meetings-spinning' : ''
            }
          />
          Refresh
        </button>

      </header>

      {/* Statistics */}

      <div className="meetings-stats">

        <div className="meetings-stat-card">
          <div className="meetings-stat-icon">
            <CalendarDays size={21} />
          </div>

          <span>Total meetings</span>

          <strong>
            {hasData ? meetings.length : '—'}
          </strong>
        </div>

        <div className="meetings-stat-card">
          <div className="meetings-stat-icon">
            <CheckCircle2 size={21} />
          </div>

          <span>Completed</span>

          <strong>
            {hasData ? completedCount : '—'}
          </strong>
        </div>

        <div className="meetings-stat-card">
          <div className="meetings-stat-icon">
            <Video size={21} />
          </div>

          <span>Active meetings</span>

          <strong>
            {hasData ? activeCount : '—'}
          </strong>
        </div>

      </div>

      {/* Meeting history */}

      <section className="meetings-card">

        <div className="meetings-card-header">
          <h3>Meeting history</h3>
          <p>Browse and filter your recorded sessions.</p>
        </div>

        {/* Filters */}

        <div className="meetings-filters">

          <div className="meetings-search">
            <Search size={18} />

            <input
              type="search"
              aria-label="Search meetings"
              placeholder="Search meetings..."
              value={search}
              onChange={(event) => {
                setSearch(event.target.value)
                setPage(1)
              }}
            />
          </div>

          <select
            aria-label="Filter by status"
            value={status}
            onChange={(event) => {
              setStatus(event.target.value)
              setPage(1)
            }}
          >
            <option value="all">All statuses</option>
            <option value="completed">Completed</option>
            <option value="active">Active</option>
            <option value="failed">Failed</option>
            <option value="cancelled">Cancelled</option>
          </select>

          <input
            type="date"
            aria-label="Filter by date"
            value={date}
            onChange={(event) => {
              setDate(event.target.value)
              setPage(1)
            }}
          />

          <button
            type="button"
            className="meetings-button"
            onClick={resetFilters}
          >
            Reset
          </button>

        </div>

        {/* Table */}

        {sessions.isPending ? (

          <div className="meetings-empty">
            <History size={32} />
            <h3>Loading meetings...</h3>
          </div>

        ) : sessions.isError ? (

          <div className="meetings-empty">
            <History size={32} />
            <h3>Could not load meetings</h3>
            <p>{sessions.error.message}</p>

            <button
              type="button"
              className="meetings-button"
              onClick={() => void sessions.refetch()}
            >
              Try again
            </button>
          </div>

        ) : visibleMeetings.length === 0 ? (

          <div className="meetings-empty">
            <History size={32} />
            <h3>No meetings found</h3>
            <p>Try changing your search or filters.</p>
          </div>

        ) : (

          <div className="meetings-table-wrapper">

            <table className="meetings-table">

              <thead>
                <tr>
                  <th>Meeting</th>
                  <th>Languages</th>
                  <th>Duration</th>
                  <th>Transcript</th>
                  <th>Status</th>
                  <th>Details</th>
                </tr>
              </thead>

              <tbody>

                {visibleMeetings.map((meeting) => (

                  <Fragment key={meeting.id}>

                    <tr>

                      <td>
                        <div className="meetings-title">

                          <div className="meetings-row-icon">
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

                      <td>{formatDuration(meeting)}</td>

                      <td>
                        <span className="meetings-transcript">
                          <FileText size={15} />

                          {meeting.save_transcript
                            ? 'Enabled'
                            : 'Disabled'}
                        </span>
                      </td>

                      <td>
                        <span
                          className={
                            `meetings-status ${meeting.status}`
                          }
                        >
                          {meeting.status}
                        </span>
                      </td>

                      <td>
                        <button
                          type="button"
                          className="meetings-detail-button"
                          aria-label="Toggle meeting details"
                          aria-expanded={expandedId === meeting.id}
                          onClick={() => toggleDetails(meeting.id)}
                        >
                          {expandedId === meeting.id
                            ? <ChevronUp size={18} />
                            : <ChevronDown size={18} />}
                        </button>
                      </td>

                    </tr>

                    {expandedId === meeting.id && (

                      <tr className="meetings-detail-row">
                        <td colSpan={6}>

                          <div className="meetings-details">

                            <div className="meetings-detail-heading">
                              <Video size={18} />

                              <h3>
                                Meeting details — #{meeting.id}
                              </h3>
                            </div>

                            <div className="meetings-detail-grid">

                              <div>
                                <span>
                                  <Clock size={14} />
                                  Started at
                                </span>

                                <strong>
                                  {formatDate(meeting.started_at)}
                                </strong>
                              </div>

                              <div>
                                <span>
                                  <Clock size={14} />
                                  Ended at
                                </span>

                                <strong>
                                  {meeting.ended_at
                                    ? formatDate(meeting.ended_at)
                                    : '—'}
                                </strong>
                              </div>

                              <div>
                                <span>Duration</span>
                                <strong>
                                  {formatDuration(meeting)}
                                </strong>
                              </div>

                              <div>
                                <span>
                                  <Languages size={14} />
                                  Source language
                                </span>

                                <strong>
                                  {getLanguageName(
                                    meeting.source_language
                                  )}
                                </strong>
                              </div>

                              <div>
                                <span>Target language</span>

                                <strong>
                                  {getLanguageName(
                                    meeting.target_language
                                  )}
                                </strong>
                              </div>

                              <div>
                                <span>Transcript recording</span>

                                <strong>
                                  {meeting.save_transcript
                                    ? 'Enabled'
                                    : 'Disabled'}
                                </strong>
                              </div>

                              <div>
                                <span>Report requested</span>

                                <strong>
                                  {meeting.generate_report
                                    ? 'Yes'
                                    : 'No'}
                                </strong>
                              </div>

                            </div>

                          </div>

                        </td>
                      </tr>

                    )}

                  </Fragment>

                ))}

              </tbody>

            </table>

          </div>

        )}

        {/* Pagination */}

        {hasData && (

          <div className="meetings-pagination">

            <span>
              Showing{' '}

              {filteredMeetings.length === 0
                ? 0
                : startIndex + 1}

              {'–'}

              {Math.min(
                startIndex + PAGE_SIZE,
                filteredMeetings.length
              )}

              {' of '}

              {filteredMeetings.length} meetings
            </span>

            <div className="meetings-pagination-controls">

              <button
                type="button"
                className="meetings-detail-button"
                aria-label="Previous page"
                disabled={currentPage <= 1}
                onClick={() => {
                  setPage(currentPage - 1)
                  setExpandedId(null)
                }}
              >
                <ChevronLeft size={18} />
              </button>

              <span>
                {currentPage} / {totalPages}
              </span>

              <button
                type="button"
                className="meetings-detail-button"
                aria-label="Next page"
                disabled={currentPage >= totalPages}
                onClick={() => {
                  setPage(currentPage + 1)
                  setExpandedId(null)
                }}
              >
                <ChevronRight size={18} />
              </button>

            </div>

          </div>

        )}

      </section>

    </div>
  )
}
