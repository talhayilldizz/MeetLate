from pydantic import BaseModel, ConfigDict
from src.schemas.summary_schema import SummaryOutput
from src.schemas.action_schema import ActionItem
from src.schemas.decision_schema import DecisionItem
from src.schemas.topic_schema import TopicItem


class ReportMeetingInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: int
    title: str
    source_language: str
    target_language: str
    started_at: str
    ended_at: str | None


class ReportStatistics(BaseModel):
    transcript_count: int
    chunk_count: int
    completed_agents: int
    llm_calls: int
    analysis_duration_ms: float


class MeetingReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: int = 1
    workflow_id: str
    output_language: str
    generated_at: str
    meeting: ReportMeetingInfo
    summary: SummaryOutput
    action_items: list[ActionItem]
    decisions: list[DecisionItem]
    topics: list[TopicItem]
    statistics: ReportStatistics