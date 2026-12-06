from dataclasses import dataclass, field
from typing import Literal

@dataclass
class PipelineContext:
    session_id: int
    direction: Literal["incoming", "outgoing"]
    source_language: str
    target_language: str
    stt_model: str
    llm_model: str
    save_transcript: bool = False
    tts_speed: float = 1.0
    # Input
    audio_bytes: bytes = field(
        default=b"",
        repr=False
    )
    # STT output
    original_text: str = ""
    segments: list[dict] = field(default_factory=list)
    duration_ms: int = 0
    # Translation output
    translated_text: str = ""
    # TTS output
    translated_audio: bytes = field(
        default=b"",
        repr=False
    )

    @property
    def input_language(self) -> str:
        if self.direction == "incoming":
            return self.target_language

        return self.source_language

    @property
    def output_language(self) -> str:
        if self.direction == "incoming":
            return self.source_language

        return self.target_language