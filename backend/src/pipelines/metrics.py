from contextlib import contextmanager
from dataclasses import dataclass
from time import perf_counter

@dataclass
class PipelineMetrics:
    stt_ms: float = 0.0
    translation_ms: float = 0.0
    tts_ms: float = 0.0
    total_ms: float = 0.0

    @contextmanager
    def measure(self, stage: str):
        fields = {
            "stt": "stt_ms",
            "translation": "translation_ms",
            "tts": "tts_ms",
            "total": "total_ms"
        }

        if stage not in fields:
            raise ValueError(
                f"Unknown pipeline stage: {stage}"
            )

        start_time = perf_counter()

        try:
            yield
        finally:
            elapsed_ms = (
                perf_counter() - start_time
            ) * 1000

            setattr(
                self,
                fields[stage],
                round(elapsed_ms, 2)
            )

    def to_dict(self) -> dict:

        return {
            "stt_ms": self.stt_ms,
            "translation_ms": self.translation_ms,
            "tts_ms": self.tts_ms,
            "total_ms": self.total_ms
        }