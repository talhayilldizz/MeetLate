from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.connection import get_db

from src.schemas.sessions_schema import (
    SessionCreate,
    SessionResponse
)

from src.controllers.sessions_controller import (
    SessionController
)


router = APIRouter(
    prefix="/api/sessions",
    tags=["Sessions"]
)


@router.post(
    "/start",
    response_model=SessionResponse,
    status_code=201
)
async def start_session(
    data: SessionCreate,
    db: AsyncSession = Depends(get_db)
):
    return await SessionController.start_session(db, data)


@router.get("", response_model=list[SessionResponse])
async def get_sessions(
    db: AsyncSession = Depends(get_db)
):
    return await SessionController.get_sessions(db)


@router.get(
    "/active",
    response_model=SessionResponse | None
)
async def get_active_session(
    db: AsyncSession = Depends(get_db)
):
    return await SessionController.get_active_session(db)


@router.get(
    "/{session_id}",
    response_model=SessionResponse
)
async def get_session(
    session_id: int,
    db: AsyncSession = Depends(get_db)
):
    return await SessionController.get_session(
        db,
        session_id
    )


@router.post(
    "/{session_id}/stop",
    response_model=SessionResponse
)
async def stop_session(
    session_id: int,
    db: AsyncSession = Depends(get_db)
):
    return await SessionController.stop_session(
        db,
        session_id
    )