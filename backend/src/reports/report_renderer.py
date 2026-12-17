import html
import re
from datetime import datetime, timezone

from src.schemas.meeting_report_schema import MeetingReport


class ReportRenderer:
    @staticmethod
    def _escape(value: str) -> str:
        value = " ".join(value.split())
        value = html.escape(
            value,
            quote=False
        )
        return re.sub(
            r"([\\`*_{}\[\]()#+.!|~-])",
            r"\\\1",
            value
        )

    @staticmethod
    def _sources(ids: list[int]) -> str:
        return ", ".join(
            f"#{item}" for item in ids
        )

    @staticmethod
    def render_json(
        report: MeetingReport
    ) -> str:
        return report.model_dump_json(
            indent=2
        )

    @classmethod
    def _timestamp(cls, value: str) -> str:
        try:
            date = datetime.fromisoformat(value)
        except ValueError:
            return cls._escape(value)

        if date.tzinfo is None:
            return date.strftime("%Y-%m-%d %H:%M")

        return date.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    @classmethod
    def render_markdown(cls, report: MeetingReport) -> str:
        is_tr = report.output_language.lower().split("-", 1)[0] == "tr"
        labels = {
            "report": "Toplantı raporu" if is_tr else "Meeting report",
            "summary": "Özet" if is_tr else "Summary",
            "decisions": "Kararlar" if is_tr else "Decisions",
            "actions": "Aksiyonlar" if is_tr else "Action items",
            "topics": "Konuşulan konular" if is_tr else "Topics discussed",
            "details": "Rapor bilgileri" if is_tr else "Report details",
            "started": "Başlangıç" if is_tr else "Started",
            "ended": "Bitiş" if is_tr else "Ended",
            "assignee": "Sorumlu" if is_tr else "Assignee",
            "deadline": "Teslim tarihi" if is_tr else "Due date",
            "rationale": "Gerekçe" if is_tr else "Rationale",
            "sources": "Transkript" if is_tr else "Transcript",
            "unknown": "Belirtilmedi" if is_tr else "Not specified",
            "empty": "Kayıt bulunamadı." if is_tr else "No items identified.",
            "session": "Oturum" if is_tr else "Session",
            "workflow": "İş akışı" if is_tr else "Workflow",
            "language": "Toplantı dilleri" if is_tr else "Meeting languages",
            "generated": "Oluşturulma" if is_tr else "Generated",
            "transcripts": "Transkript segmenti" if is_tr else "Transcript segments",
            "chunks": "Analiz parçası" if is_tr else "Analysis chunks",
            "agents": "Tamamlanan ajan" if is_tr else "Completed agents",
            "calls": "Model çağrısı" if is_tr else "Model calls",
            "duration": "Analiz süresi" if is_tr else "Analysis duration"
        }

        escape = cls._escape
        meeting = report.meeting
        started = cls._timestamp(meeting.started_at)
        ended = cls._timestamp(meeting.ended_at) if meeting.ended_at else labels["unknown"]
        sources = labels["sources"]
        empty = labels["empty"]
        lines = [
            f"# {escape(meeting.title)}",
            "",
            f"*{labels['report']} · Meetlate*",
            "",
            f"**{labels['started']}** {started} · **{labels['ended']}** {ended}",
            "",
            f"## {labels['summary']}",
            "",
            escape(report.summary.summary),
            "",
            f"*{sources} {cls._sources(report.summary.transcript_ids)}*",
            "",
            f"## {labels['decisions']}",
            ""
        ]

        if not report.decisions:
            lines.extend([empty, ""])

        for item in report.decisions:
            lines.extend([f"- **{escape(item.decision)}**", ""])
            if item.rationale:
                lines.extend([
                    f"  **{labels['rationale']}** {escape(item.rationale)}",
                    ""
                ])
            lines.extend([
                f"  *{sources} {cls._sources(item.transcript_ids)}*",
                ""
            ])

        lines.extend([f"## {labels['actions']}", ""])
        if not report.action_items:
            lines.extend([empty, ""])

        for item in report.action_items:
            assignee = escape(item.assignee or labels["unknown"])
            deadline = escape(item.deadline or labels["unknown"])
            lines.extend([
                f"- **{escape(item.task)}**",
                "",
                f"  **{labels['assignee']}** {assignee} · "
                f"**{labels['deadline']}** {deadline}",
                "",
                f"  *{sources} {cls._sources(item.transcript_ids)}*",
                ""
            ])

        lines.extend([f"## {labels['topics']}", ""])
        if not report.topics:
            lines.append(empty)

        for item in report.topics:
            lines.append(
                f"- {escape(item.topic)} · *{sources} {cls._sources(item.transcript_ids)}*"
            )

        stats = report.statistics
        lines.extend([
            "",
            "---",
            "",
            f"## {labels['details']}",
            "",
            f"- **{labels['session']}** #{meeting.session_id} · "
            f"**{labels['language']}** {escape(meeting.source_language.upper())} → "
            f"{escape(meeting.target_language.upper())}",
            f"- **{labels['workflow']}** {escape(report.workflow_id)}",
            f"- **{labels['generated']}** {cls._timestamp(report.generated_at)}",
            f"- **{labels['transcripts']}** {stats.transcript_count} · "
            f"**{labels['chunks']}** {stats.chunk_count}",
            f"- **{labels['agents']}** {stats.completed_agents} · "
            f"**{labels['calls']}** {stats.llm_calls} · "
            f"**{labels['duration']}** {stats.analysis_duration_ms / 1000:.2f} s",
            ""
        ])

        return "\n".join(lines)
