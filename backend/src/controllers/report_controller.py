import asyncio
import logging
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import REPORTS_DIR
from src.models.report import Report
from src.models.session import MeetingSession
from src.reports.report_store import ReportGenerationBlocker, ReportStore
from src.runtime.report_task_manager import report_task_manager
from src.schemas.report_api_schema import (
    ReportContentResponse,
    ReportGenerateResponse,
    ReportDeleteResponse
)


logger = logging.getLogger(__name__)


class ReportController:

    @staticmethod
    async def get_reports(
        db: AsyncSession
    ) -> list[Report]:
        statement = (
            select(Report)
            .where(
                Report.format == "md",
                Report.status == "completed"
            )
            .order_by(
                Report.created_at.desc(),
                Report.id.desc()
            )
        )
        result = await db.execute(
            statement
        )
        return list(
            result.scalars().all()
        )

    @staticmethod
    async def get_session_reports(
        db: AsyncSession,
        session_id: int
    ) -> list[Report]:
        session = await db.get(
            MeetingSession,
            session_id
        )

        if session is None:

            raise HTTPException(
                status_code=404,
                detail="Session not found"
            )

        statement = (
            select(Report)
            .where(
                Report.session_id == session_id,
                Report.format == "md",
                Report.status == "completed"
            )
            .order_by(
                Report.created_at.desc(),
                Report.id.desc()
            )
        )
        result = await db.execute(
            statement
        )
        return list(
            result.scalars().all()
        )

    @staticmethod
    async def get_report(
        db: AsyncSession,
        report_id: int
    ) -> Report:
        report = await db.get(
            Report,
            report_id
        )
        if (
            report is None
            or report.format != "md"
            or report.status != "completed"
        ):
            raise HTTPException(
                status_code=404,
                detail="Report not found"
            )

        return report

    @staticmethod
    def resolve_report_path(
        report: Report,
        require_exists: bool = True
    ) -> Path:
        if not report.file_path:
            raise HTTPException(
                status_code=404,
                detail="Report file not found"
            )

        root_directory = Path(
            REPORTS_DIR
        ).resolve()

        file_path = Path(
            report.file_path
        ).resolve()

        try:
            relative_path = file_path.relative_to(
                root_directory
            )
            parts = relative_path.parts

            if (
                len(parts) != 4
                or parts[0] != str(report.session_id)
                or parts[1] != "reports"
                or parts[3] != "report.md"
            ):
                raise ValueError(
                    "Invalid report path"
                )

            if str(UUID(parts[2])) != parts[2]:
                raise ValueError(
                    "Invalid workflow directory"
                )

        except ValueError:
            raise HTTPException(
                status_code=403,
                detail="Invalid report file path"
            )

        if require_exists and not file_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Report file not found"
            )

        return file_path

    @classmethod
    async def get_report_content(
        cls,
        db: AsyncSession,
        report_id: int
    ) -> ReportContentResponse:
        report = await cls.get_report(
            db=db,
            report_id=report_id
        )

        file_path = cls.resolve_report_path(
            report
        )

        try:
            content = await asyncio.to_thread(
                file_path.read_text,
                encoding="utf-8"
            )

        except FileNotFoundError:
            raise HTTPException(
                status_code=404,
                detail="Report file not found"
            )

        except (OSError, UnicodeError):
            raise HTTPException(
                status_code=500,
                detail="Could not read report file"
            )

        return ReportContentResponse(
            report_id=report.id,
            session_id=report.session_id,
            title=report.title,
            content=content
        )

    @staticmethod
    async def generate_report(
        db: AsyncSession,
        session_id: int
    ) -> ReportGenerateResponse:
        blocker = await ReportStore.get_generation_blocker(
            db, session_id, manual=True
        )
        if blocker is not None:
            raise HTTPException(
                status_code=(
                    404
                    if blocker is ReportGenerationBlocker.SESSION_NOT_FOUND
                    else 409
                ),
                detail=blocker.value
            )

        scheduled = report_task_manager.schedule(
            session_id=session_id,
            manual=True
        )

        if not scheduled:

            raise HTTPException(
                status_code=409,
                detail="Report task could not be scheduled"
            )

        return ReportGenerateResponse(
            session_id=session_id,
            status="scheduled",
            message="Report generation scheduled"
        )


    @classmethod
    async def delete_report(
        cls,
        db: AsyncSession,
        report_id: int
    ) -> ReportDeleteResponse:
        try:
            await db.execute(
                text("BEGIN IMMEDIATE")
            )

            report = await cls.get_report(
                db=db,
                report_id=report_id
            )

            session_id = report.session_id
            markdown_path = cls.resolve_report_path(
                report,
                require_exists=False
            )

            json_path = markdown_path.parent / "report.json"

            if (
                Path(report.file_path) != markdown_path
                or json_path.resolve() != json_path
            ):
                raise HTTPException(
                    status_code=403,
                    detail="Invalid report file path"
                )

            result = await db.execute(
                select(Report)
                .where(
                    Report.session_id == session_id,
                    Report.format == "json",
                    Report.file_path == str(json_path)
                )
            )

            json_reports = result.scalars().all()

            await db.delete(report)
            for json_report in json_reports:
                await db.delete(json_report)

            await db.commit()

        except Exception:
            await db.rollback()
            raise

        files_removed = True

        for path in (markdown_path, json_path):
            try:
                await asyncio.to_thread(
                    path.unlink,
                    missing_ok=True
                )

            except OSError:
                files_removed = False
                logger.warning(
                    "Report file cleanup failed | Report: %s",
                    report_id
                )

        try:
            await asyncio.to_thread(
                markdown_path.parent.rmdir
            )

        except OSError:
            pass

        return ReportDeleteResponse(
            report_id=report_id,
            session_id=session_id,
            status="deleted",
            files_removed=files_removed
        )
