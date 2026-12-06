from typing import Literal
from pydantic import BaseModel, Field


class PipelineRequest(BaseModel):
    session_id: int = Field(gt=0)
    direction: Literal["incoming", "outgoing"]
    speed: float = Field(
        default=1.0,
        ge=0.5,
        le=2.0
    )
    start_ms: int | None = Field(
        default=None,
        ge=0
    )