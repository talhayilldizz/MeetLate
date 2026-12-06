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

@asynccontextmanager
async def lifespan(app: FastAPI):

    try:
        await init_db()
        print("Database initialized successfully.")

        yield

    finally:
        await engine.dispose()
        print("Database connection closed.")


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