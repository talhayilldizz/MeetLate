from datetime import datetime, timezone

from fastapi import HTTPException, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.session import MeetingSession
from src.models.settings import Settings
from src.runtime.model_lifecycle import model_lifecycle_lock
from src.runtime.model_manager import model_manager
from src.runtime.task_cleanup import finish_before_cancel

from src.schemas.pipeline_schema import PipelineRequest

from src.pipelines.context import PipelineContext
from src.pipelines.speech_to_speech_pipeline import (
    SpeechToSpeechPipeline
)

from src.controllers.transcript_controller import (
    TranscriptController
)


class PipelineController:

    MAX_FILE_SIZE = 10 * 1024 * 1024

    @staticmethod
    async def translate_audio(
        db: AsyncSession,
        file: UploadFile,
        data: PipelineRequest
    ):

        received_at = datetime.now(timezone.utc)
        async with model_lifecycle_lock:
            return await PipelineController._translate_locked(db, file, data, received_at)

    @staticmethod
    async def _translate_locked(
        db: AsyncSession,
        file: UploadFile,
        data: PipelineRequest,
        received_at: datetime
    ):

        session = await db.get(
            MeetingSession,
            data.session_id
        )

        if session is None:
            raise HTTPException(
                status_code=404,
                detail="Session not found"
            )

        if session.status != "active":
            raise HTTPException(
                status_code=409,
                detail="Session is not active"
            )

        settings = await db.get(Settings, 1)

        if settings is None:
            raise HTTPException(
                status_code=404,
                detail="Settings not found"
            )

        context = PipelineContext(
            session_id=session.id,
            direction=data.direction,
            source_language=session.source_language,
            target_language=session.target_language,
            stt_model=settings.stt_model,
            llm_model=settings.llm_model,
            save_transcript=bool(session.save_transcript),
            tts_speed=data.speed
        )

        session_started_at = datetime.fromisoformat(
            session.started_at
        )

        if session_started_at.tzinfo is None:
            session_started_at = session_started_at.replace(
                tzinfo=timezone.utc
            )

        # Inference sırasında DB transaction'ı açık kalmasın
        await db.rollback()

        try:
            audio_bytes = await file.read(
                PipelineController.MAX_FILE_SIZE + 1
            )
        finally:
            await file.close()

        if not audio_bytes:
            raise HTTPException(
                status_code=400,
                detail="Audio file is empty"
            )

        if len(audio_bytes) > PipelineController.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Audio file is too large"
            )

        context.audio_bytes = audio_bytes

        if not model_manager.is_ready_for(
            context.stt_model, context.llm_model,
            context.source_language, context.target_language
        ):
            raise HTTPException(status_code=503, detail="AI models are not ready")

        # Speech-to-Speech Pipeline
        try:

            context, metrics = await finish_before_cancel(
                SpeechToSpeechPipeline.run(context)
            )

        except FileNotFoundError as error:

            raise HTTPException(
                status_code=503,
                detail=str(error)
            ) from error

        except ValueError as error:

            raise HTTPException(
                status_code=400,
                detail=str(error)
            ) from error

        except Exception as error:

            raise HTTPException(
                status_code=500,
                detail="Audio translation failed"
            ) from error

        # Transcript kaydı
        transcript_id = None

        if context.save_transcript:

            if data.start_ms is not None:

                start_ms = data.start_ms

            else:

                elapsed_ms = int(
                    (received_at - session_started_at)
                    .total_seconds() * 1000
                )

                start_ms = max(
                    0,
                    elapsed_ms - context.duration_ms
                )

            end_ms = start_ms + context.duration_ms

            transcript_id = await (
                TranscriptController.save_translated_transcript(
                    db=db,
                    session_id=context.session_id,
                    direction=context.direction,
                    original_text=context.original_text,
                    translated_text=context.translated_text,
                    start_ms=start_ms,
                    end_ms=end_ms,
                    require_active=True
                )
            )

        # Response headers
        headers = {
            "X-Session-Id": str(context.session_id),
            "X-Direction": context.direction,
            "X-Input-Language": context.input_language,
            "X-Output-Language": context.output_language,
            "X-STT-Latency-Ms": str(metrics.stt_ms),
            "X-Translation-Latency-Ms": str(
                metrics.translation_ms
            ),
            "X-TTS-Latency-Ms": str(metrics.tts_ms),
            "X-Total-Latency-Ms": str(metrics.total_ms),
            "Cache-Control": "no-store",
            "Content-Disposition":
                'attachment; filename="translated_audio.wav"'
        }

        if transcript_id is not None:

            headers["X-Transcript-Id"] = str(transcript_id)

        return Response(
            content=context.translated_audio,
            media_type="audio/wav",
            headers=headers
        )
