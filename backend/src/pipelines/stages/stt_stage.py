from fastapi.concurrency import run_in_threadpool
from src.engines.stt.whisper_engine import WhisperEngine
from src.pipelines.context import PipelineContext

class STTStage:
    @staticmethod
    async def run(
        context: PipelineContext
    ) -> None:
        result = await run_in_threadpool(
            WhisperEngine.transcribe,
            context.audio_bytes,
            context.input_language,
            context.stt_model
        )

        context.original_text = result["text"].strip()
        context.segments = result["segments"]
        context.duration_ms = result["duration_ms"]