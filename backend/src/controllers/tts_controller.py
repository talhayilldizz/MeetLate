from time import perf_counter
from fastapi import HTTPException, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.settings import Settings
from src.schemas.tts_schema import TTSRequest
from src.engines.tts.piper_engine import PiperEngine

class TTSController:

    @staticmethod
    async def synthesize(
        db: AsyncSession,
        data: TTSRequest
    ):
        settings = await db.get(Settings, 1)
        if settings is None:
            raise HTTPException(
                status_code=404,
                detail="Settings not found"
            )

        language = (
            settings.source_language
            if data.direction == "incoming"
            else settings.target_language
        )

        await db.rollback()
        start_time = perf_counter()
        try:
            audio_bytes = await run_in_threadpool(
                PiperEngine.synthesize,
                data.text,
                language,
                data.speed
            )
        except FileNotFoundError as error:
            raise HTTPException(
                status_code=503,
                detail=str(error)
            )
        except ValueError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error)
            )
        except Exception as error:
            raise HTTPException(
                status_code=500,
                detail="Text-to-speech processing failed"
            ) from error
        latency_ms = (
            perf_counter() - start_time
        ) * 1000
        return Response(
            content=audio_bytes,
            media_type="audio/wav",
            headers={
                "X-TTS-Language": language,
                "X-Latency-Ms": str(round(latency_ms, 2)),
                "Cache-Control": "no-store"
            }
        )