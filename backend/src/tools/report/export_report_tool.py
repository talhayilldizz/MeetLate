import asyncio
import os
import tempfile
from pathlib import Path
from typing import Any, Literal
from uuid import UUID
from src.core.config import REPORTS_DIR
from src.reports.report_renderer import ReportRenderer
from src.schemas.meeting_report_schema import MeetingReport
from src.tools.base_tool import (
    BaseTool,
    ToolArguments,
    ToolContext
)


class ExportReportArguments(ToolArguments):
    report: MeetingReport
    format: Literal[
        "json",
        "md"
    ]


class ExportReportTool(
    BaseTool[ExportReportArguments]
):
    name = "export_report"
    description = (
        "Exports a structured meeting report "
        "to the local file system."
    )
    input_schema = ExportReportArguments
    @staticmethod
    def _atomic_write(
        path: Path,
        content: str
    ) -> int:

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        encoded_content = content.encode("utf-8")
        temporary_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=path.parent,
                prefix=".report-",
                delete=False
            ) as file:
                temporary_path = Path(file.name)
                file.write(encoded_content)
                file.flush()
                os.fsync(file.fileno())
            os.replace(
                temporary_path,
                path
            )

            return len(encoded_content)

        finally:
            if temporary_path is not None:
                temporary_path.unlink(
                    missing_ok=True
                )

    async def run(
        self,
        arguments: ExportReportArguments,
        context: ToolContext
    ) -> dict[str, Any]:
        report = arguments.report
        session_id = context.session_id
        if session_id is None or session_id <= 0:
            raise ValueError(
                "Meeting context is required"
            )

        if report.meeting.session_id != session_id:
            raise ValueError(
                "Report session mismatch"
            )

        if (
            not context.workflow_id
            or report.workflow_id != context.workflow_id
        ):
            raise ValueError(
                "Report workflow mismatch"
            )

        # Workflow ID'yi dogrulayarak dosya yolu olustur.

        workflow_id = str(
            UUID(context.workflow_id)
        )
        report_directory = (
            Path(REPORTS_DIR)
            / str(session_id)
            / "reports"
            / workflow_id
        )

        # Istenen formata donustur.

        if arguments.format == "json":
            content = ReportRenderer.render_json(
                report
            )

            filename = "report.json"

        elif arguments.format == "md":
            content = ReportRenderer.render_markdown(
                report
            )

            filename = "report.md"

        else:
            raise ValueError(
                "Unsupported report format"
            )

        file_path = report_directory / filename

        # Dosya yazma islemini event loop disinda yap.

        size_bytes = await asyncio.to_thread(
            self._atomic_write,
            file_path,
            content
        )

        return {
            "session_id": session_id,
            "workflow_id": workflow_id,
            "format": arguments.format,
            "filename": filename,
            "file_path": str(file_path.resolve()),
            "size_bytes": size_bytes
        }