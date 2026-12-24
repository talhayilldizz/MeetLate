import asyncio
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.session import MeetingSession
from src.models.settings import Settings
from src.runtime.connection_manager import connection_manager
from src.database.connection import AsyncSessionLocal


model_lifecycle_lock = asyncio.Lock()


async def has_active_meeting(db: AsyncSession) -> bool:
    active_id = await db.scalar(
        select(MeetingSession.id)
        .where(MeetingSession.status == "active")
        .limit(1)
    )
    return active_id is not None


def translation_configuration(settings: Settings) -> dict:
    return {
        "stt_model": settings.stt_model,
        "llm_model": settings.llm_model,
        "source_language": settings.source_language,
        "target_language": settings.target_language
    }


@asynccontextmanager
async def report_model_slot(
    has_active_meeting: Callable[[], Awaitable[bool]]
):
    while True:
        # Registration and session start take the same lock. A stopping
        # connection owns its slot until the worker and its children exit.
        await connection_manager.wait_until_idle()
        async with model_lifecycle_lock:
            if connection_manager.has_connections:
                continue
            if not await has_active_meeting():
                yield
                return

        await asyncio.sleep(2)

@asynccontextmanager
async def model_download_slot():
    
    async with model_lifecycle_lock:
        async with AsyncSessionLocal() as db:
            busy = (
                connection_manager.has_connections
                or await has_active_meeting(db)
            )

            await db.rollback()

        if busy:
            raise RuntimeError(
                "Cannot download models during an active meeting"
            )

        yield
