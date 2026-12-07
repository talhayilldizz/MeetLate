import logging

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.settings import Settings
from src.runtime.model_manager import model_manager


logger = logging.getLogger(__name__)


class ModelController:

    @staticmethod
    def get_status():

        return model_manager.get_status()

    @staticmethod
    async def preload(
        db: AsyncSession,
        force: bool = False
    ):

        settings = await db.get(Settings, 1)

        if settings is None:
            raise HTTPException(
                status_code=404,
                detail="Settings not found"
            )

        stt_model = settings.stt_model
        llm_model = settings.llm_model

        source_language = settings.source_language
        target_language = settings.target_language

        await db.rollback()

        try:

            return await model_manager.prepare(
                stt_model=stt_model,
                llm_model=llm_model,
                source_language=source_language,
                target_language=target_language,
                force=force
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

            logger.exception(
                "Model preparation failed"
            )

            raise HTTPException(
                status_code=500,
                detail="Model preparation failed"
            ) from error