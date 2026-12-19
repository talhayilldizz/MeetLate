from src.engines.translation.translation_engine import TranslationEngine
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

        translated_text = await TranslationEngine.translate(
            text=context.original_text,
            source_language=context.input_language,
            target_language=context.output_language,
            model=context.llm_model
        )

        context.translated_text = translated_text.strip()