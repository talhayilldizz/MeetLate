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


class TopicItem(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True
    )

    topic: str = Field(
        min_length=1,
        max_length=150,
        description="Main topic discussed in the meeting."
    )

    transcript_ids: list[TranscriptID] = Field(
        min_length=1,
        description="Transcript IDs supporting the topic."
    )


class TopicOutput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    topics: list[TopicItem] = Field(
        max_length=10,
        description="Main topics extracted from the input."
    )


class TopicResult(BaseModel):
    topics: list[TopicItem]
    session_id: int
    workflow_id: str
    output_language: str
    analyzed_transcript_count: int
    chunk_count: int
    llm_calls: int