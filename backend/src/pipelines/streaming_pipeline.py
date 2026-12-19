from src.audio.speech_buffer import (
    SpeechBuffer,
    SpeechSegment
)
from src.pipelines.context import PipelineContext
from src.pipelines.speech_to_speech_pipeline import (
    SpeechToSpeechPipeline
)
from time import perf_counter
from collections.abc import Callable, Awaitable

from src.pipelines.stages.stt_stage import STTStage
from src.pipelines.stages.streaming_translation_stage import (
    StreamingTranslationStage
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

    async def translate_segment_stream(
        self,
        segment: SpeechSegment,
        on_audio: Callable[
            [int, str, bytes],
            Awaitable[None]
        ]
    ) -> dict:
        start_time = perf_counter()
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

        # Speech-to-Text
        stt_start = perf_counter()
        await STTStage.run(context)

        stt_ms = (
            perf_counter() - stt_start
        ) * 1000

        if not context.original_text.strip():
            raise ValueError("No speech detected")

        # Streaming Translation + Early TTS
        streaming_start = perf_counter()
        streaming_metrics = await (
            StreamingTranslationStage.run(
                context=context,
                on_audio=on_audio
            )
        )
        offset_ms = (
            streaming_start - start_time
        ) * 1000

        metrics = {
            "stt_ms": round(stt_ms, 2),
            "translation_ms":
                streaming_metrics["translation_ms"],
            "tts_ms":
                streaming_metrics["tts_ms"],
            "first_sentence_ms": round(
                offset_ms +
                streaming_metrics["first_sentence_ms"],
                2
            ),
            "first_audio_ms": round(
                offset_ms +
                streaming_metrics["first_audio_ms"],
                2
            ),
            "audio_count":
                streaming_metrics["audio_count"],
            "total_ms": round(
                (perf_counter() - start_time) * 1000,
                2
            )
        }

        return {
            "type": "translation_completed",
            "session_id": self.session_id,
            "direction": self.direction,
            "start_ms": segment.start_ms,
            "end_ms": segment.end_ms,
            "duration_ms": segment.duration_ms,
            "original_text": context.original_text,
            "translated_text": context.translated_text,
            "metrics": metrics
        }