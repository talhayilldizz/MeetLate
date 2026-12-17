import asyncio
from pathlib import Path
from typing import Any
from uuid import UUID
from src.core.config import REPORTS_DIR
from src.schemas.meeting_report_schema import MeetingReport
from src.reports.report_store import ReportStore
from src.tools.base_tool import ToolContext
from src.tools.tool_executor import ToolExecutor
from src.tools.tool_registry import ToolRegistry
from src.tools.registry_factory import create_tool_registry


class ReportPersistence:
    SUPPORTED_FORMATS = (
        "json",
        "md"
    )

    def __init__(
        self,
        registry: ToolRegistry | None = None
    ):
        self.registry = (
            registry
            if registry is not None
            else create_tool_registry()
        )
        self.executor = ToolExecutor(
            registry=self.registry,
            allowed_tools=["export_report"]
        )

        self.store = ReportStore()

    @classmethod
    def _get_paths(
        cls,
        report: MeetingReport
    ) -> dict[str, str]:
        session_id = report.meeting.session_id

        if session_id <= 0:
            raise ValueError(
                "Invalid session ID"
            )

        workflow_id = str(
            UUID(report.workflow_id)
        )

        if workflow_id != report.workflow_id:
            raise ValueError(
                "Invalid workflow ID format"
            )

        directory = (
            Path(REPORTS_DIR)
            / str(session_id)
            / "reports"
            / workflow_id
        )
        return {
            file_format: str(
                (
                    directory
                    / f"report.{file_format}"
                ).resolve()
            )
            for file_format in cls.SUPPORTED_FORMATS
        }

    async def save(
        self,
        report: MeetingReport
    ) -> list[dict[str, Any]]:
        paths = self._get_paths(
            report
        )
        report_ids = await self.store.start(
            report=report,
            paths=paths
        )
        context = ToolContext(
            session_id=report.meeting.session_id,
            workflow_id=report.workflow_id
        )

        saved_reports: list[dict[str, Any]] = []

        try:
            for file_format in self.SUPPORTED_FORMATS:

                result = await self.executor.execute(
                    name="export_report",
                    arguments={
                        "report": report.model_dump(
                            mode="json"
                        ),
                        "format": file_format
                    },
                    context=context
                )

                if not result["success"]:
                    raise RuntimeError(
                        f"Report export failed: "
                        f"{file_format} - "
                        f"{result.get('error_code')}"
                    )

                data = result["data"]

                if data["file_path"] != paths[file_format]:
                    raise RuntimeError(
                        "Report file path mismatch"
                    )

                if data["session_id"] != context.session_id:
                    raise RuntimeError(
                        "Report session mismatch"
                    )

                if data["workflow_id"] != context.workflow_id:
                    raise RuntimeError(
                        "Report workflow mismatch"
                    )

                if data["format"] != file_format:
                    raise RuntimeError(
                        "Report format mismatch"
                    )

                file_path = Path(
                    data["file_path"]
                )

                if not file_path.is_file():
                    raise RuntimeError(
                        "Exported file not found"
                    )

                if file_path.stat().st_size != data["size_bytes"]:
                    raise RuntimeError(
                        "Report file size mismatch"
                    )

                saved_reports.append({
                    "report_id": report_ids[file_format],
                    **data
                })

        except (Exception, asyncio.CancelledError):
            await self.store.fail(
                report_ids=report_ids
            )
            raise


        await self.store.complete(
            report_ids=report_ids
        )
        return [
            {
                **item,
                "status": "completed"
            }
            for item in saved_reports
        ]