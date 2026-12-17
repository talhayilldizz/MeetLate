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


class ActionItem(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True
    )

    task: str = Field(
        min_length=1,
        max_length=300,
        description="Description of the actionable task."
    )

    assignee: str | None = Field(
        min_length=1,
        max_length=120,
        description="Responsible person or null."
    )

    deadline: str | None = Field(
        min_length=1,
        max_length=120,
        description="Explicit deadline or null."
    )

    transcript_ids: list[TranscriptID] = Field(
        min_length=1,
        description="Transcript IDs supporting the task."
    )


class ActionOutput(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )

    action_items: list[ActionItem] = Field(
        max_length=12,
        description="Action items extracted from the input."
    )


class ActionResult(BaseModel):
    action_items: list[ActionItem]
    session_id: int
    workflow_id: str
    output_language: str
    analyzed_transcript_count: int
    chunk_count: int
    llm_calls: int