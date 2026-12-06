from src.pipelines.context import PipelineContext
from src.pipelines.metrics import PipelineMetrics
from src.pipelines.stages.stt_stage import STTStage
from src.pipelines.stages.translation_stage import TranslationStage
from src.pipelines.stages.tts_stage import TTSStage


class SpeechToSpeechPipeline:
    @staticmethod
    async def run(
        context: PipelineContext
    ) -> tuple[PipelineContext, PipelineMetrics]:
        metrics = PipelineMetrics()

        if not context.audio_bytes:
            raise ValueError("Audio data cannot be empty")

        with metrics.measure("total"):

            # Speech-to-Text
            with metrics.measure("stt"):
                await STTStage.run(context)

            if not context.original_text:
                raise ValueError("No speech detected")

            # Translation
            with metrics.measure("translation"):
                await TranslationStage.run(context)

            if not context.translated_text:
                raise ValueError("Translation result is empty")

            # Text-to-Speech
            with metrics.measure("tts"):
                await TTSStage.run(context)

            if not context.translated_audio:
                raise ValueError("Generated audio is empty")

        return context, metrics