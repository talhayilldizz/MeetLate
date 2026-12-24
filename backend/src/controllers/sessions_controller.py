from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from src.runtime.report_task_manager import (
    report_task_manager
)
from src.database.base import utc_now
from src.models.session import MeetingSession
from src.models.settings import Settings
from src.schemas.sessions_schema import SessionCreate
from src.runtime.model_manager import model_manager
from src.runtime.connection_manager import connection_manager
from src.runtime.model_lifecycle import model_lifecycle_lock
from src.runtime.downloads.download_manager import download_manager


class SessionController:

    @staticmethod
    async def _start_session_locked(
        db: AsyncSession,
        data: SessionCreate
    ):
        try:
            await db.execute(text("BEGIN IMMEDIATE"))

            active_session = await SessionController.get_active_session(db)

            if active_session is not None:
                raise HTTPException(
                    status_code=409,
                    detail="There is already an active session"
                )

            settings = await db.get(Settings, 1)

            if settings is None:
                raise HTTPException(
                    status_code=404,
                    detail="Settings not found"
                )

            source_language = (
                data.source_language
                if data.source_language is not None
                else settings.source_language
            )

            target_language = (
                data.target_language
                if data.target_language is not None
                else settings.target_language
            )

            save_transcript = (
                data.save_transcript
                if data.save_transcript is not None
                else settings.save_transcript
            )

            generate_report = (
                data.generate_report
                if data.generate_report is not None
                else settings.auto_generate_report
            )

            if not source_language.strip() or not target_language.strip():
                raise HTTPException(
                    status_code=400,
                    detail="Languages cannot be empty"
                )

            if source_language == target_language:
                raise HTTPException(
                    status_code=400,
                    detail="Source and target languages must be different"
                )

            if generate_report == 1 and save_transcript == 0:
                raise HTTPException(
                    status_code=400,
                    detail="Transcript saving must be enabled for reports"
                )

            # Model readiness kontrolü
            if not model_manager.is_ready_for(
                stt_model=settings.stt_model,
                llm_model=settings.llm_model,
                source_language=source_language,
                target_language=target_language
            ):
                raise HTTPException(
                    status_code=503,
                    detail="AI models are not ready for this meeting"
                )

            session = MeetingSession(
                title=data.title,
                source_language=source_language,
                target_language=target_language,
                save_transcript=save_transcript,
                generate_report=generate_report,
                status="active"
            )

            db.add(session)

            await db.commit()

        except Exception:
            await db.rollback()
            raise

        await db.refresh(session)

        return session

    @staticmethod
    async def start_session(
        db: AsyncSession,
        data: SessionCreate
    ):
        if (
            model_lifecycle_lock.locked()
            or download_manager.has_active_download()
        ):
            raise HTTPException(
                status_code=503,
                detail="AI models are busy. Please try again."
            )

        async with model_lifecycle_lock:
            if download_manager.has_active_download():
                raise HTTPException(
                    status_code=503,
                    detail="Model download is in progress"
                )
            return await SessionController._start_session_locked(
                db=db,
                data=data
            )

    @staticmethod
    async def get_active_session(db: AsyncSession):

        statement = (
            select(MeetingSession)
            .where(MeetingSession.status == "active")
            .limit(1)
        )

        result = await db.execute(statement)

        return result.scalar_one_or_none()

    @staticmethod
    async def get_sessions(db: AsyncSession):

        statement = select(MeetingSession).order_by(
            MeetingSession.id.desc()
        )

        result = await db.execute(statement)

        return result.scalars().all()

    @staticmethod
    async def get_session(
        db: AsyncSession,
        session_id: int
    ):

        session = await db.get(MeetingSession, session_id)

        if session is None:
            raise HTTPException(
                status_code=404,
                detail="Session not found"
            )

        return session

    @staticmethod
    async def stop_session(
        db: AsyncSession,
        session_id: int
    ):

        try:
            await db.execute(text("BEGIN IMMEDIATE"))
            session = await SessionController.get_session(
                db,
                session_id
            )
            if session.status != "active":
                raise HTTPException(
                    status_code=409,
                    detail="Session is not active"
                )
            session.status = "completed"
            session.ended_at = utc_now()

            await db.commit()

        except Exception:
            await db.rollback()
            raise


        connection_manager.request_stop(session_id)
        await db.refresh(session)

        if session.generate_report and session.save_transcript:
            report_task_manager.schedule(
                session_id=session_id
            )

        return session