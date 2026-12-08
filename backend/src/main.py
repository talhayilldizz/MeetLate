from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from src.core.config import APP_NAME
from src.database.init_db import init_db
from src.database.connection import (
    engine,
    AsyncSessionLocal
)
from src.routers.settings_router import router as settings_router
from src.routers.sessions_router import router as session_router
from src.routers.transcript_router import router as transcript_router
from src.routers.translation_router import router as translation_router
from src.routers.stt_router import router as stt_router
from src.routers.tts_router import router as tts_router
from src.routers.pipeline_router import router as pipeline_router
from src.routers.model_router import router as model_router
from src.runtime.model_manager import model_manager
import asyncio
import logging
from contextlib import suppress, asynccontextmanager
from src.database.connection import AsyncSessionLocal
from src.controllers.model_controller import ModelController
from src.routers.streaming_router import router as streaming_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

logger = logging.getLogger(__name__)
async def preload_on_startup():
    try:
        async with AsyncSessionLocal() as db:
            await ModelController.preload(db)

    except Exception:
        logger.exception(
            "Automatic model preparation failed"
        )

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    preload_task = asyncio.create_task(
        preload_on_startup()
    )
    app.state.preload_task = preload_task
    try:
        yield

    finally:
        if not preload_task.done():
            preload_task.cancel()
            with suppress(asyncio.CancelledError):
                await preload_task

        try:
            await model_manager.shutdown()

        finally:
            await engine.dispose()

app = FastAPI(
    title=APP_NAME,
    version="0.1.0",
    lifespan=lifespan
)
app.include_router(settings_router)
app.include_router(session_router)
app.include_router(transcript_router)
app.include_router(translation_router)
app.include_router(stt_router)
app.include_router(tts_router)
app.include_router(pipeline_router)
app.include_router(model_router)
app.include_router(streaming_router)



@app.get("/")
async def root():
    return {
        "application": APP_NAME,
        "status": "running"
    }


@app.get("/health")
async def health():

    async with AsyncSessionLocal() as session:
        await session.execute(text("SELECT 1"))

    return {
        "status": "healthy",
        "database": "connected"
    }