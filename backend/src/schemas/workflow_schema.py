from typing import Any, Literal
from pydantic import BaseModel


class AgentExecutionResult(BaseModel):
    run_id: int
    agent_name: str
    status: Literal[
        "completed",
        "failed"
    ]
    result: dict[str, Any] | None = None
    error_message: str | None = None
    duration_ms: float


class WorkflowResult(BaseModel):
    workflow_id: str
    session_id: int
    status: Literal[
        "completed",
        "partial",
        "failed"
    ]
    output_language: str
    transcript_count: int
    chunk_count: int
    total_agents: int
    completed_agents: int
    failed_agents: int
    total_duration_ms: float
    agents: list[AgentExecutionResult]