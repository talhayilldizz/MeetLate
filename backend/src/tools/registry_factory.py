from src.tools.tool_registry import ToolRegistry

from src.tools.meeting.get_meeting_tool import (
    GetMeetingTool
)

from src.tools.transcript.get_transcripts_tool import (
    GetTranscriptsTool
)

from src.tools.report.export_report_tool import (
    ExportReportTool
)


def create_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        GetMeetingTool()
    )
    registry.register(
        GetTranscriptsTool()
    )
    registry.register(
        ExportReportTool()
    )

    return registry