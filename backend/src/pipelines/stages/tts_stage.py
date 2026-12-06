from fastapi.concurrency import run_in_threadpool
from src.engines.tts.piper_engine import PiperEngine
from src.pipelines.context import PipelineContext


class TTSStage:
    @staticmethod
    async def run(context: PipelineContext) -> None:
        if not context.translated_text:
            return

        audio_bytes = await run_in_threadpool(
            PiperEngine.synthesize,
            context.translated_text,
            context.output_language,
            context.tts_speed
        )

        context.translated_audio = audio_bytes