from time import perf_counter
import httpx
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.settings import Settings
from src.schemas.translation_schema import TranslationRequest
from src.engines.translation.qwen_engine import QwenEngine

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

class TranslationController:
    @staticmethod
    async def translate(
        db: AsyncSession,
        data: TranslationRequest
    ):
        settings = await db.get(Settings, 1)
        if settings is None:
            raise HTTPException(
                status_code=404,
                detail="Settings not found"
            )

        source = settings.source_language
        target = settings.target_language
        model = settings.llm_model

        if data.direction == "incoming":
            source, target = target, source

        if source == target:
            raise HTTPException(
                status_code=400,
                detail="Source and target languages must be different"
            )

        if source not in LANGUAGES or target not in LANGUAGES:
            raise HTTPException(
                status_code=400,
                detail="Unsupported language"
            )

        await db.rollback()
        start_time = perf_counter()

        try:
            translated_text = await QwenEngine.translate(
                text = data.text,
                source_language=LANGUAGES[source],
                target_language=LANGUAGES[target],
                model=model
            )

        except httpx.TimeoutException:
            raise HTTPException(
                status_code=504,
                detail="Ollama request timed out"
            )
        
        except httpx.ConnectError:
            raise HTTPException(
                status_code=503,
                detail="Ollama server is not running or reachable"
            )
        
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404:
                raise HTTPException(
                    status_code=404,
                    detail=f"Model not found: {model}"
                )

            raise HTTPException(
                status_code=502,
                detail="Ollama returned an error"
            )
        
        except (httpx.RequestError, ValueError, KeyError, TypeError):
            raise HTTPException(
                status_code=502,
                detail="Translation engine failed"
            )

        latency_ms = (
            perf_counter() - start_time
        ) * 1000

        return {
            "original_text": data.text,
            "translated_text": translated_text,
            "source_language": source,
            "target_language": target,
            "direction": data.direction,
            "model": model,
            "latency_ms": round(latency_ms, 2)
        }

    @staticmethod
    async def get_models():
        try:
            return await QwenEngine.get_models()
        except (httpx.HTTPError, ValueError):

            raise HTTPException(
                status_code=503,
                detail="Unable to connect to Ollama"
            )
