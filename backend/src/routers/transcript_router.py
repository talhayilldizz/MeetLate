from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from src.database.connection import get_db
from src.schemas.transcript_schema import (
    TranscriptCreate,
    TranscriptResponse
)
from src.controllers.transcript_controller import (
    TranscriptController
)


router = APIRouter(
    prefix="/api/transcripts",
    tags=["Transcripts"]
)


@router.post(
    "",
    response_model=TranscriptResponse,
    status_code=201
)
async def create_transcript(
    data: TranscriptCreate,
    db: AsyncSession = Depends(get_db)
):

    return await TranscriptController.create_transcript(
        db,
        data
    )


@router.get(
    "/session/{session_id}",
    response_model=list[TranscriptResponse]
)
async def get_session_transcripts(
    session_id: int,
    db: AsyncSession = Depends(get_db)
):

    return await TranscriptController.get_session_transcripts(
        db,
        session_id
    )


@router.get(
    "/{transcript_id}",
    response_model=TranscriptResponse
)
async def get_transcript(
    transcript_id: int,
    db: AsyncSession = Depends(get_db)
):

    return await TranscriptController.get_transcript(
        db,
        transcript_id
    )