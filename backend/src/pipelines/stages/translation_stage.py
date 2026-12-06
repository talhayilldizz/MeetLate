from src.engines.translation.qwen_engine import QwenEngine
from src.pipelines.context import PipelineContext


class TranslationStage:

    LANGUAGES = {
        "tr": "Turkish",
        "en": "English",
        "de": "German",
        "fr": "French",
        "es": "Spanish",
        "it": "Italian",
        "ru": "Russian",
        "ar": "Arabic",
        "zh": "Chinese",
        "ja": "Japanese",
        "ko": "Korean"
    }

    @classmethod
    async def run(cls, context: PipelineContext) -> None:

        if not context.original_text:
            return

        source = cls.LANGUAGES.get(context.input_language)
        target = cls.LANGUAGES.get(context.output_language)

        if source is None or target is None:
            raise ValueError(
                "Unsupported translation language"
            )

        translated_text = await QwenEngine.translate(
            text=context.original_text,
            source_language=source,
            target_language=target,
            model=context.llm_model
        )

        context.translated_text = translated_text.strip()