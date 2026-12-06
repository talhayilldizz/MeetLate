from datetime import datetime, timezone
from fastapi import HTTPException, Response, UploadFile
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.session import MeetingSession
from src.models.settings import Settings
from src.models.transcript import Transcript
from src.schemas.pipeline_schema import PipelineRequest
from src.pipelines.context import PipelineContext
from src.pipelines.speech_to_speech_pipeline import (
    SpeechToSpeechPipeline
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

        
        try:
            context, metrics = await SpeechToSpeechPipeline.run(
                context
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
            try:
                await db.execute(text("BEGIN IMMEDIATE"))
                active_session = await db.get(
                    MeetingSession,
                    context.session_id,
                    populate_existing=True
                )
                if (
                    active_session is None
                    or active_session.status != "active"
                ):
                    raise HTTPException(
                        status_code=409,
                        detail="Session is no longer active"
                    )

                if active_session.save_transcript:
                    transcript = Transcript(
                        session_id=context.session_id,
                        direction=context.direction,
                        speaker_label=(
                            "self"
                            if context.direction == "outgoing"
                            else "peer"
                        ),
                        original_text=context.original_text,
                        translated_text=context.translated_text,
                        start_ms=start_ms,
                        end_ms=end_ms,
                        created_at=datetime.now(
                            timezone.utc
                        ).isoformat()
                    )
                    db.add(transcript)
                    await db.flush()
                    transcript_id = transcript.id
                await db.commit()

            except Exception:
                await db.rollback()
                raise

        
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