from pydantic import BaseModel


class STTSegment(BaseModel):
    start_ms: int
    end_ms: int
    text: str


class STTResponse(BaseModel):
    text: str
    language: str
    model: str
    duration_ms: int
    speech_duration_ms: int
    latency_ms: float
    segments: list[STTSegment]