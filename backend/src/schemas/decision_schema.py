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


class DecisionItem(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True
    )

    decision: str = Field(
        min_length=1,
        max_length=300,
        description="The finalized meeting decision."
    )

    rationale: str | None = Field(
        min_length=1,
        max_length=400,
        description="Explicit reason for the decision or null."
    )

    transcript_ids: list[TranscriptID] = Field(
        min_length=1,
        description="Transcript IDs supporting the decision."
    )


class DecisionOutput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    decisions: list[DecisionItem] = Field(
        max_length=10,
        description="Decisions extracted from the transcripts."
    )


class DecisionResult(BaseModel):
    decisions: list[DecisionItem]
    session_id: int
    workflow_id: str
    output_language: str
    analyzed_transcript_count: int
    chunk_count: int
    llm_calls: int