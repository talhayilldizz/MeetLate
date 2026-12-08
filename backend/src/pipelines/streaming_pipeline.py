from src.audio.speech_buffer import (
    SpeechBuffer,
    SpeechSegment
)

from src.pipelines.context import PipelineContext
from src.pipelines.speech_to_speech_pipeline import (
    SpeechToSpeechPipeline
)


class StreamingPipeline:

    def __init__(
        self,
        session_id: int,
        direction: str,
        source_language: str,
        target_language: str,
        stt_model: str,
        llm_model: str,
        save_transcript: bool = False,
        tts_speed: float = 1.0
    ):

        if direction not in ("incoming", "outgoing"):
            raise ValueError("Invalid direction")

        self.session_id = session_id
        self.direction = direction

        self.source_language = source_language
        self.target_language = target_language

        self.stt_model = stt_model
        self.llm_model = llm_model

        self.save_transcript = save_transcript
        self.tts_speed = tts_speed

        self._buffer = SpeechBuffer()

    def process_frame(
        self,
        pcm_bytes: bytes
    ) -> dict | None:

        return self._buffer.process_frame(pcm_bytes)

    async def translate_segment(
        self,
        segment: SpeechSegment
    ) -> dict:

        context = PipelineContext(
            session_id=self.session_id,
            direction=self.direction,
            source_language=self.source_language,
            target_language=self.target_language,
            stt_model=self.stt_model,
            llm_model=self.llm_model,
            save_transcript=self.save_transcript,
            tts_speed=self.tts_speed,
            audio_bytes=segment.to_wav()
        )

        context, metrics = await (
            SpeechToSpeechPipeline.run(context)
        )

        return {
            "type": "translation_completed",
            "session_id": self.session_id,
            "direction": self.direction,
            "start_ms": segment.start_ms,
            "end_ms": segment.end_ms,
            "duration_ms": segment.duration_ms,
            "original_text": context.original_text,
            "translated_text": context.translated_text,
            "translated_audio": context.translated_audio,
            "metrics": metrics.to_dict()
        }

    def flush(self) -> dict | None:

        return self._buffer.flush()

    def reset(self) -> None:

        self._buffer.reset()