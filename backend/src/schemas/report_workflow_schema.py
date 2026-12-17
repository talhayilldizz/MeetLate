from typing import Literal
from pydantic import BaseModel
from src.schemas.meeting_report_schema import MeetingReport


class SavedReportFile(BaseModel):
    report_id: int
    session_id: int
    workflow_id: str
    format: Literal["json", "md"]
    filename: str
    file_path: str
    size_bytes: int
    status: Literal["completed"]


class ReportWorkflowResult(BaseModel):
    session_id: int
    workflow_id: str
    status: Literal["completed"]
    output_language: str
    report: MeetingReport
    files: list[SavedReportFile]
    analysis_duration_ms: float
    report_generation_ms: float
    persistence_duration_ms: float
    total_duration_ms: float