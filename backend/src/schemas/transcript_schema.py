from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TranscriptCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: int = Field(gt=0)
    direction: Literal["incoming", "outgoing"]
    speaker_label: str | None = None
    original_text: str = Field(min_length=1)
    translated_text: str | None = None
    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_time(self):

        if self.end_ms < self.start_ms:
            raise ValueError(
                "end_ms cannot be less than start_ms"
            )

        return self


class TranscriptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: int
    direction: Literal["incoming", "outgoing"]
    speaker_label: str | None
    original_text: str
    translated_text: str | None
    start_ms: int
    end_ms: int
    created_at: str