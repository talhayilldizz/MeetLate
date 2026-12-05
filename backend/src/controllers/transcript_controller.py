from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.transcript import Transcript
from src.models.session import MeetingSession
from src.schemas.transcript_schema import TranscriptCreate


class TranscriptController:

    @staticmethod
    async def create_transcript(
        db: AsyncSession,
        data: TranscriptCreate
    ):

        await db.execute(text("BEGIN IMMEDIATE"))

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

        if session.save_transcript == 0:
            raise HTTPException(
                status_code=403,
                detail="Transcript saving is disabled"
            )

        transcript = Transcript(
            **data.model_dump()
        )

        db.add(transcript)

        await db.commit()
        await db.refresh(transcript)

        return transcript

    @staticmethod
    async def get_session_transcripts(
        db: AsyncSession,
        session_id: int
    ):

        session = await db.get(
            MeetingSession,
            session_id
        )

        if session is None:
            raise HTTPException(
                status_code=404,
                detail="Session not found"
            )

        statement = (
            select(Transcript)
            .where(Transcript.session_id == session_id)
            .order_by(
                Transcript.start_ms.asc(),
                Transcript.id.asc()
            )
        )

        result = await db.execute(statement)

        return result.scalars().all()

    @staticmethod
    async def get_transcript(
        db: AsyncSession,
        transcript_id: int
    ):

        transcript = await db.get(
            Transcript,
            transcript_id
        )

        if transcript is None:
            raise HTTPException(
                status_code=404,
                detail="Transcript not found"
            )

        return transcript