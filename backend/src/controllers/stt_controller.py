from fastapi import HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.settings import Settings
from src.engines.stt.whisper_engine import WhisperEngine


class STTController:
    MAX_FILE_SIZE = 10 * 1024 * 1024

    @staticmethod
    async def transcribe(
        db: AsyncSession,
        file: UploadFile,
        direction: str
    ):
        settings = await db.get(Settings, 1)
        if settings is None:
            raise HTTPException(
                status_code=404,
                detail="Settings not found"
            )

        language = (
            settings.target_language
            if direction == "incoming"
            else settings.source_language
        )

        model_name = settings.stt_model
        await db.rollback()

        try:
            audio_bytes = await file.read(
                STTController.MAX_FILE_SIZE + 1
            )
        finally:
            await file.close()

        if not audio_bytes:
            raise HTTPException(
                status_code=400,
                detail="Audio file is empty"
            )

        if len(audio_bytes) > STTController.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Audio file exceeds 10 MB"
            )

        try:
            result = await run_in_threadpool(
                WhisperEngine.transcribe,
                audio_bytes,
                language,
                model_name
            )
            return result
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
        except Exception:
            raise HTTPException(
                status_code=500,
                detail="Speech-to-text processing failed"
            )