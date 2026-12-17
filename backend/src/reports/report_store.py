from enum import StrEnum

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.connection import AsyncSessionLocal
from src.models.report import Report
from src.models.session import MeetingSession
from src.models.transcript import Transcript
from src.schemas.meeting_report_schema import MeetingReport


class ReportGenerationBlocker(StrEnum):
    SESSION_NOT_FOUND = "Session not found"
    SESSION_INCOMPLETE = "Session must be completed"
    AUTOMATIC_REPORT_DISABLED = "Automatic report generation was disabled"
    TRANSCRIPT_RECORDING_DISABLED = "Transcript recording was disabled"
    NO_TRANSCRIPTS = "Session has no transcripts"
    REPORT_EXISTS = "Report already exists"


class ReportStore:

    @staticmethod
    async def get_generation_blocker(
        db: AsyncSession,
        session_id: int,
        *,
        manual: bool
    ) -> ReportGenerationBlocker | None:
        session = await db.get(MeetingSession, session_id)
        if session is None:
            return ReportGenerationBlocker.SESSION_NOT_FOUND
        if session.status != "completed":
            return ReportGenerationBlocker.SESSION_INCOMPLETE
        if not manual and not session.generate_report:
            return ReportGenerationBlocker.AUTOMATIC_REPORT_DISABLED
        if not session.save_transcript:
            return ReportGenerationBlocker.TRANSCRIPT_RECORDING_DISABLED

        transcript_id = await db.scalar(
            select(Transcript.id)
            .where(Transcript.session_id == session_id)
            .limit(1)
        )
        if transcript_id is None:
            return ReportGenerationBlocker.NO_TRANSCRIPTS

        report_id = await db.scalar(
            select(Report.id)
            .where(
                Report.session_id == session_id,
                Report.format == "md",
                Report.status == "completed"
            )
            .limit(1)
        )
        if report_id is not None:
            return ReportGenerationBlocker.REPORT_EXISTS

        return None

    @staticmethod
    async def start(
        report: MeetingReport,
        paths: dict[str, str]
    ) -> dict[str, int]:

        async with AsyncSessionLocal() as db:
            await db.execute(
                text("BEGIN IMMEDIATE")
            )

            existing = await db.scalar(
                select(Report.id)
                .where(
                    Report.file_path.in_(
                        list(paths.values())
                    )
                )
                .limit(1)
            )

            if existing is not None:
                raise ValueError(
                    "Report workflow already registered"
                )

            report_ids: dict[str, int] = {}

            for file_format, file_path in paths.items():
                record = Report(
                    session_id=report.meeting.session_id,
                    title=report.meeting.title,
                    format=file_format,
                    file_path=file_path,
                    status="processing"
                )
                db.add(record)
                await db.flush()

                report_ids[file_format] = record.id

            await db.commit()

            return report_ids

    @staticmethod
    async def _finish(
        report_ids: dict[str, int],
        status: str
    ) -> None:

        async with AsyncSessionLocal() as db:
            for report_id in report_ids.values():
                record = await db.get(
                    Report,
                    report_id
                )

                if record is None:
                    raise ValueError(
                        f"Report not found: {report_id}"
                    )

                if record.status != "processing":
                    raise ValueError(
                        "Report is not processing"
                    )

                record.status = status

            await db.commit()

    @classmethod
    async def complete(
        cls,
        report_ids: dict[str, int]
    ) -> None:
        await cls._finish(
            report_ids=report_ids,
            status="completed"
        )

    @classmethod
    async def fail(
        cls,
        report_ids: dict[str, int]
    ) -> None:

        await cls._finish(
            report_ids=report_ids,
            status="failed"
        )
