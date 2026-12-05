from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class SessionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(
        default="Yeni Toplantı",
        min_length=1,
        max_length=200
    )
    source_language: str | None = None
    target_language: str | None = None

    save_transcript: Literal[0, 1] | None = None
    generate_report: Literal[0, 1] | None = None

class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    source_language: str
    target_language: str
    started_at: str
    ended_at: str | None
    status: str
    save_transcript: Literal[0, 1]
    generate_report: Literal[0, 1]