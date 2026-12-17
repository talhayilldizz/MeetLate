from typing import Annotated
from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)
TranscriptID = Annotated[
    int,
    Field(gt=0)
]


class SummaryOutput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True
    )

    summary: str = Field(
        min_length=1,
        max_length=600,
        description="Concise and factual meeting summary."
    )

    transcript_ids: list[TranscriptID] = Field(
        min_length=1,
        max_length=20,
        description="Transcript IDs supporting the summary."
    )


class SummaryResult(SummaryOutput):
    session_id: int
    workflow_id: str
    output_language: str
    analyzed_transcript_count: int
    chunk_count: int
    llm_calls: int