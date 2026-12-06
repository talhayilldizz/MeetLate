from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class TTSRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    text: str = Field(
        min_length=1,
        max_length=1500
    )

    direction: Literal["incoming", "outgoing"]

    speed: float = Field(
        default=1.0,
        ge=0.5,
        le=2.0
    )