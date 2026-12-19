import logging
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.settings import Settings
from src.runtime.model_manager import model_manager
from src.runtime.connection_manager import connection_manager
from src.runtime.model_lifecycle import (
    has_active_meeting,
    model_lifecycle_lock,
    translation_configuration
)

logger = logging.getLogger(__name__)


class ModelController:

    @staticmethod
    def get_status():

        return model_manager.get_status()

    @staticmethod
    async def _preload_locked(
        db: AsyncSession,
        force: bool = False
    ):

        settings = await db.get(Settings, 1)

        if settings is None:
            raise HTTPException(
                status_code=404,
                detail="Settings not found"
            )

        configuration = translation_configuration(settings)
        busy = connection_manager.has_connections or await has_active_meeting(db)
        await db.rollback()

        if busy:
            if not force and model_manager.is_ready_for(**configuration):
                return {**model_manager.get_status(), "cached": True}
            raise HTTPException(
                status_code=409,
                detail="Cannot preload during a meeting or stream shutdown"
            )

        try:
            return await model_manager.prepare(**configuration, force=force)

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

            logger.exception(
                "Model preparation failed"
            )

            raise HTTPException(
                status_code=500,
                detail="Model preparation failed"
            ) from error

    @staticmethod
    async def preload(
        db: AsyncSession,
        force: bool = False
    ):
        async with model_lifecycle_lock:
            return await ModelController._preload_locked(
                db=db,
                force=force
            )
