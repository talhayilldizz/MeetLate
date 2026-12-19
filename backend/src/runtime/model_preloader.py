import asyncio

from time import perf_counter

from src.engines.stt.whisper_engine import WhisperEngine
from src.engines.translation.translation_engine import TranslationEngine
from src.engines.tts.piper_engine import PiperEngine
from src.runtime.task_cleanup import finish_before_cancel


class ModelPreloader:
    _lock = asyncio.Lock()

    SAMPLE_TEXTS = {
        "tr": "Merhaba, bugün toplantımıza başlıyoruz.",
        "en": "Hello, today we are starting our meeting."
    }

    @classmethod
    async def warmup_tts(
        cls,
        language: str
    ) -> bytes:

        return await finish_before_cancel(asyncio.to_thread(
            PiperEngine.synthesize,
            cls.SAMPLE_TEXTS[language],
            language,
            1.0
        ))

    @staticmethod
    async def warmup_stt(
        audio_bytes: bytes,
        language: str,
        model: str
    ):

        result = await finish_before_cancel(asyncio.to_thread(
            WhisperEngine.transcribe,
            audio_bytes,
            language,
            model
        ))

        if not result["text"].strip():
            raise RuntimeError("STT warm-up failed")

    @classmethod
    async def warmup_translation(
        cls,
        source_language: str,
        target_language: str,
        model: str
    ):

        result = await finish_before_cancel(TranslationEngine.translate(
            text=cls.SAMPLE_TEXTS[source_language],
            source_language=source_language,
            target_language=target_language,
            model=model
        ))

        if not result.strip():
            raise RuntimeError("Translation warm-up failed")

    @classmethod
    async def prepare(
        cls,
        stt_model: str,
        llm_model: str,
        source_language: str,
        target_language: str
    ) -> dict:

        if (
            source_language not in cls.SAMPLE_TEXTS
            or target_language not in cls.SAMPLE_TEXTS
        ):
            raise ValueError("Unsupported warm-up language")

        if source_language == target_language:
            raise ValueError("Languages must be different")

        async with cls._lock:

            total_start = perf_counter()

            # TTS Warm-up
            start = perf_counter()
            source_audio = await cls.warmup_tts(
                source_language
            )
            target_audio = await cls.warmup_tts(
                target_language
            )
            tts_ms = (perf_counter() - start) * 1000

            # STT Warm-up
            start = perf_counter()
            await cls.warmup_stt(
                source_audio,
                source_language,
                stt_model
            )
            await cls.warmup_stt(
                target_audio,
                target_language,
                stt_model
            )
            stt_ms = (perf_counter() - start) * 1000

            # Translation Warm-up
            start = perf_counter()

            await cls.warmup_translation(
                source_language,
                target_language,
                llm_model
            )

            await cls.warmup_translation(
                target_language,
                source_language,
                llm_model
            )

            translation_ms = (
                perf_counter() - start
            ) * 1000

            total_ms = (
                perf_counter() - total_start
            ) * 1000

            return {
                "status": "ready",
                "stt_model": stt_model,
                "llm_model": llm_model,
                "languages": [
                    source_language,
                    target_language
                ],
                "metrics": {
                    "stt_ms": round(stt_ms, 2),
                    "translation_ms": round(
                        translation_ms, 2
                    ),
                    "tts_ms": round(tts_ms, 2),
                    "total_ms": round(total_ms, 2)
                }
            }
