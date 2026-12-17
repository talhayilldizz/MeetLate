import { useState } from "react";

import {
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import ReactMarkdown from "react-markdown";

import { getSessions } from "../../api/session";

import {
  getReports,
  getReportContent,
  getPendingReports,
  generateReport,
  deleteReport,
  getReportDownloadUrl,
} from "../../api/reports";

import "./reports.css";


function formatDate(value: string): string {

  return new Date(value).toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

}


export default function Reports() {

  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");

  const [selectedReportId, setSelectedReportId] =
    useState<number | null>(null);

  const [selectedSessionId, setSelectedSessionId] =
    useState<number | null>(null);

  const [showGenerate, setShowGenerate] =
    useState(false);

  const [busy, setBusy] = useState(false);

  const [message, setMessage] = useState("");

  const [error, setError] = useState("");


  // REPORT LIST

  const reportsQuery = useQuery({
    queryKey: ["reports", "list"],
    queryFn: getReports,
    refetchInterval: 3000,
  });


  // MEETING LIST

  const sessionsQuery = useQuery({
    queryKey: ["sessions"],
    queryFn: getSessions,
  });


  // REPORT GENERATION STATUS

  const pendingQuery = useQuery({
    queryKey: ["reports", "pending"],
    queryFn: getPendingReports,
    refetchInterval: 2000,
  });


  const reports = reportsQuery.data ?? [];

  const sessions = sessionsQuery.data ?? [];

  const pendingIds = pendingQuery.data ?? [];


  // FILTER REPORTS

  const filteredReports = reports.filter((report) => {

    const value = (
      `${report.title} ${report.session_id}`
    ).toLowerCase();

    return value.includes(search.toLowerCase());

  });


  // SELECTED REPORT

  const selectedReport =
    filteredReports.find(
      (report) => report.id === selectedReportId
    ) ??
    filteredReports[0] ??
    null;


  // REPORT CONTENT

  const contentQuery = useQuery({

    queryKey: [
      "reports",
      "content",
      selectedReport?.id,
    ],

    queryFn: () =>
      getReportContent(selectedReport!.id),

    enabled: selectedReport !== null,

  });


  // ELIGIBLE MEETINGS

  const eligibleSessions = sessions.filter((session) => {

    const hasReport = reports.some(
      (report) =>
        report.session_id === session.id
    );

    return (
      session.status === "completed" &&
      Boolean(session.save_transcript) &&
      !hasReport
    );

  });


  const selectedSession =
    eligibleSessions.find(
      (session) => session.id === selectedSessionId
    ) ??
    eligibleSessions[0] ??
    null;


  const isGenerating =
    selectedSession !== null &&
    pendingIds.includes(selectedSession.id);


  // REFRESH QUERIES

  async function refreshReports() {

    await Promise.all([

      queryClient.invalidateQueries({
        queryKey: ["reports", "list"],
      }),

      queryClient.invalidateQueries({
        queryKey: ["reports", "pending"],
      }),

    ]);

  }


  // GENERATE REPORT

  async function handleGenerate() {

    if (!selectedSession || busy || isGenerating) {
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");

    try {

      await generateReport(selectedSession.id);

      setMessage(
        "Report generation scheduled. The report will appear when completed."
      );

      setShowGenerate(false);

      await refreshReports();

    } catch (error) {

      setError(
        error instanceof Error
          ? error.message
          : "Could not generate report"
      );

    } finally {

      setBusy(false);

    }

  }


  // DELETE REPORT

  async function handleDelete() {

    if (!selectedReport || busy) {
      return;
    }

    const reportId = selectedReport.id;

    const confirmed = window.confirm(
      "Delete this report? Meeting transcripts will be preserved."
    );

    if (!confirmed) {
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");

    try {

      const result = await deleteReport(reportId);

      queryClient.removeQueries({
        queryKey: ["reports", "content", reportId],
      });

      setSelectedReportId(null);

      setMessage(
        result.files_removed
          ? "Report deleted successfully."
          : "Report deleted, but some local files could not be removed."
      );

      await refreshReports();

    } catch (error) {

      setError(
        error instanceof Error
          ? error.message
          : "Could not delete report"
      );

    } finally {

      setBusy(false);

    }

  }


  return (

    <div className="reports-page">

      {/* PAGE HEADER */}

      <header className="reports-header">

        <div>
          <h1>Reports</h1>

          <p>
            View and manage your AI-generated meeting reports.
          </p>
        </div>

        <button
          className="reports-primary-button"
          onClick={() => setShowGenerate(!showGenerate)}
          disabled={busy}
        >
          + Generate Report
        </button>

      </header>


      {/* STATISTICS */}

      <div className="reports-statistics">

        <div className="reports-stat-card">
          <span>Total Reports</span>
          <strong>{reports.length}</strong>
        </div>

        <div className="reports-stat-card">
          <span>Available Meetings</span>
          <strong>{eligibleSessions.length}</strong>
        </div>

        <div className="reports-stat-card">
          <span>Pending / Processing</span>
          <strong>{pendingIds.length}</strong>
        </div>

      </div>


      {/* MESSAGES */}

      {error && (
        <div className="reports-error" role="alert">
          {error}
        </div>
      )}

      {message && (
        <div className="reports-message" role="status">
          {message}
        </div>
      )}

      {pendingQuery.isError && (
        <div className="reports-error">
          Report generation status is unavailable.
        </div>
      )}


      {/* GENERATE REPORT PANEL */}

      {showGenerate && (

        <section className="reports-generate-panel">

          <h3>Generate Meeting Report</h3>

          <p>
            Select a completed meeting with saved transcripts.
          </p>

          {sessionsQuery.isError ? (

            <p>Could not load meetings.</p>

          ) : sessionsQuery.isLoading ? (

            <p>Loading meetings...</p>

          ) : eligibleSessions.length === 0 ? (

            <p>No available meetings found.</p>

          ) : (

            <div className="reports-generate-controls">

              <select
                value={selectedSession?.id ?? ""}
                onChange={(event) =>
                  setSelectedSessionId(
                    Number(event.target.value)
                  )
                }
              >

                {eligibleSessions.map((session) => (

                  <option
                    key={session.id}
                    value={session.id}
                  >
                    #{session.id} — {session.title}
                  </option>

                ))}

              </select>

              <button
                className="reports-primary-button"
                disabled={
                  busy ||
                  isGenerating ||
                  pendingQuery.isError
                }
                onClick={handleGenerate}
              >
                {isGenerating
                  ? "Processing..."
                  : busy
                    ? "Submitting..."
                    : "Generate"}
              </button>

            </div>

          )}

        </section>

      )}


      {/* GENERATION STATUS */}

      {pendingIds.length > 0 && (

        <div className="reports-processing">

          <span className="reports-spinner" />

          Generating or waiting to generate reports for
          {` ${pendingIds.length} meeting(s)...`}

        </div>

      )}


      {/* MAIN CONTENT */}

      <div className="reports-layout">

        {/* REPORT LIST */}

        <aside className="reports-list-panel">

          <div className="reports-list-header">

            <h3>Meeting Reports</h3>

            <input
              type="search"
              placeholder="Search reports..."
              value={search}
              onChange={(event) =>
                setSearch(event.target.value)
              }
            />

          </div>


          <div className="reports-list">

            {reportsQuery.isLoading && (
              <div className="reports-empty">
                Loading reports...
              </div>
            )}

            {reportsQuery.isError && (
              <div className="reports-empty">
                Could not load reports.
              </div>
            )}

            {reportsQuery.isSuccess &&
              filteredReports.length === 0 && (
                <div className="reports-empty">
                  No reports found.
                </div>
              )}

            {filteredReports.map((report) => (

              <button

                key={report.id}

                className={
                  `reports-list-item ${
                    selectedReport?.id === report.id
                      ? "selected"
                      : ""
                  }`
                }

                onClick={() => {
                  setSelectedReportId(report.id);
                  setError("");
                  setMessage("");
                }}

              >

                <div className="reports-file-icon">
                  MD
                </div>

                <div className="reports-list-info">

                  <strong>{report.title}</strong>

                  <span>
                    Session #{report.session_id}
                  </span>

                  <small>
                    {formatDate(report.created_at)}
                  </small>

                </div>

              </button>

            ))}

          </div>

        </aside>


        {/* REPORT PREVIEW */}

        <section className="reports-preview-panel">

          {!selectedReport ? (

            <div className="reports-preview-empty">

              <h3>No report selected</h3>

              <p>
                Select a meeting report to view its contents.
              </p>

            </div>

          ) : (

            <>

              <div className="reports-preview-header">

                <div>

                  <h2>{selectedReport.title}</h2>

                  <span>
                    Session #{selectedReport.session_id}
                    {" · "}
                    {formatDate(selectedReport.created_at)}
                  </span>

                </div>

                <div className="reports-preview-actions">

                  <a
                    className="reports-secondary-button"
                    href={getReportDownloadUrl(
                      selectedReport.id
                    )}
                    download
                  >
                    Download
                  </a>

                  <button
                    className="reports-delete-button"
                    onClick={handleDelete}
                    disabled={busy}
                  >
                    Delete
                  </button>

                </div>

              </div>


              <article className="reports-markdown">

                {contentQuery.isLoading ? (

                  <p>Loading report...</p>

                ) : contentQuery.isError ? (

                  <p>Could not load report content.</p>

                ) : (

                  <ReactMarkdown

                    skipHtml

                    components={{
                      img: () => null,
                      a: ({ children }) => (
                        <span>{children}</span>
                      ),
                    }}

                  >
                    {contentQuery.data?.content ?? ""}
                  </ReactMarkdown>

                )}

              </article>

            </>

          )}

        </section>

      </div>

    </div>

  );

}
