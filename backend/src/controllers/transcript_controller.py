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

        try:

            await db.execute(text("BEGIN IMMEDIATE"))

            session = await db.get(
                MeetingSession,
                data.session_id,
                populate_existing=True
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

            if not session.save_transcript:

                raise HTTPException(
                    status_code=403,
                    detail="Transcript saving is disabled"
                )

            transcript = Transcript(
                **data.model_dump()
            )

            db.add(transcript)

            await db.commit()

        except Exception:

            await db.rollback()
            raise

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

    @staticmethod
    async def save_translated_transcript(
        db: AsyncSession,
        session_id: int,
        direction: str,
        original_text: str,
        translated_text: str,
        start_ms: int,
        end_ms: int,
        require_active: bool = False
    ) -> int | None:

        try:

            await db.execute(text("BEGIN IMMEDIATE"))

            session = await db.get(
                MeetingSession,
                session_id,
                populate_existing=True
            )

            # Toplantının aktifliğini kontrol et
            if (
                session is None
                or session.status != "active"
            ):

                if require_active:

                    raise HTTPException(
                        status_code=409,
                        detail="Session is no longer active"
                    )

                await db.rollback()

                return None

            # Kullanıcının kayıt iznini kontrol et
            if not session.save_transcript:

                await db.rollback()

                return None

            # Transcript kaydını oluştur
            transcript = Transcript(
                session_id=session_id,
                direction=direction,
                speaker_label=(
                    "self"
                    if direction == "outgoing"
                    else "peer"
                ),
                original_text=original_text,
                translated_text=translated_text,
                start_ms=start_ms,
                end_ms=end_ms
            )

            db.add(transcript)

            await db.flush()

            transcript_id = transcript.id

            await db.commit()

            return transcript_id

        except Exception:

            await db.rollback()
            raise