from collections.abc import AsyncIterator
from src.engines.llm.ollama_engine import OllamaEngine
from src.engines.translation.qwen_engine import QwenEngine
from src.engines.translation.translategemma_engine import (
    TranslateGemmaEngine
)

class TranslationEngine:
    @staticmethod
    def _get_engine(model: str):
        model_family = (
            model.strip()
            .lower()
            .split(":", 1)[0]
        )

        if model_family == "translategemma":
            return TranslateGemmaEngine

        return QwenEngine

    @classmethod
    async def translate(
        cls,
        text: str,
        source_language: str,
        target_language: str,
        model: str
    ) -> str:
        engine = cls._get_engine(model)
        return await engine.translate(
            text=text,
            source_language=source_language,
            target_language=target_language,
            model=model
        )

    @classmethod
    def translate_stream(
        cls,
        text: str,
        source_language: str,
        target_language: str,
        model: str
    ) -> AsyncIterator[str]:
        engine = cls._get_engine(model)
        return engine.translate_stream(
            text=text,
            source_language=source_language,
            target_language=target_language,
            model=model
        )

    @staticmethod
    async def unload(model: str) -> None:
        await OllamaEngine.unload(model=model)
