from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class TranslationRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )
    text: str = Field(
        min_length=1,
        max_length=1500
    )

    direction: Literal["incoming", "outgoing"]


class TranslationResponse(BaseModel):
    original_text: str
    translated_text: str
    source_language: str
    target_language: str
    direction: Literal["incoming", "outgoing"]
    model: str
    latency_ms: float