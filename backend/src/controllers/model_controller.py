import logging
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.settings import Settings
from src.runtime.model_manager import model_manager
from src.runtime.connection_manager import connection_manager
from src.runtime.downloads.download_manager import download_manager
from src.runtime.downloads.download_history import DownloadHistory
import asyncio
from src.runtime.hardware_detector import HardwareDetector
from src.runtime.model_lifecycle import (
    has_active_meeting,
    model_lifecycle_lock,
    translation_configuration
)
from src.runtime.model_catalog import ModelCatalog
from src.runtime.model_discovery import ModelDiscovery
from src.runtime.model_lifecycle import model_download_slot
from src.runtime.model_catalog import ModelCatalog
from src.engines.stt.whisper_engine import WhisperEngine
from src.runtime.task_cleanup import finish_before_cancel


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

    @staticmethod
    def get_catalog():
        return ModelCatalog.get_models()

    @staticmethod
    async def get_inventory(db: AsyncSession):

        settings = await db.get(Settings, 1)

        if settings is None:

            raise HTTPException(
                status_code=404,
                detail="Settings not found"
            )

        configuration = {
            "stt_model": settings.stt_model,
            "llm_model": settings.llm_model,
            "source_language": settings.source_language,
            "target_language": settings.target_language
        }

        await db.rollback()

        return await ModelDiscovery.get_inventory(
            **configuration
        )

    @staticmethod
    async def get_hardware():
        return await asyncio.to_thread(
            HardwareDetector.detect
        )

    @staticmethod
    def get_downloads():
        return download_manager.get_downloads()

    @staticmethod
    async def get_download(download_id: str):
        try:
            return download_manager.get_download(
                download_id
            )

        except KeyError:
            record = await DownloadHistory.get_by_id(
                download_id
            )
            if record is None:
                raise HTTPException(
                    status_code=404,
                    detail="Download not found"
                )

            return record

    @staticmethod
    async def start_download(
        db: AsyncSession,
        model_id: str
    ):
        if (
            model_lifecycle_lock.locked()
            or download_manager.has_active_download()
        ):
            raise HTTPException(
                status_code=409,
                detail="AI models are busy"
            )

        async with model_lifecycle_lock:
            busy = (
                connection_manager.has_connections
                or await has_active_meeting(db)
            )
            await db.rollback()

            if busy:
                raise HTTPException(
                    status_code=409,
                    detail="Cannot download during a meeting"
                )

            try:
                return await download_manager.start_download(
                    model_id=model_id,
                    slot=model_download_slot
                )

            except ValueError as error:
                raise HTTPException(
                    status_code=400,
                    detail=str(error)
                ) from error

            except RuntimeError as error:
                raise HTTPException(
                    status_code=409,
                    detail=str(error)
                ) from error


    @staticmethod
    def cancel_download(download_id: str):
        try:
            return download_manager.cancel_download(
                download_id
            )

        except KeyError as error:
            raise HTTPException(
                status_code=404,
                detail="Download not found"
            ) from error

        except RuntimeError as error:
            raise HTTPException(
                status_code=409,
                detail=str(error)
            ) from error


    @staticmethod
    async def delete_model(
        db: AsyncSession,
        model_id: str
    ):
        try:
            model = ModelCatalog.get_model(model_id)

        except ValueError as error:
            raise HTTPException(
                status_code=404,
                detail=str(error)
            ) from error

        if model.required or not model.selectable:
            raise HTTPException(
                status_code=409,
                detail="Cannot delete a required model"
            )

        if model.provider != "faster-whisper":
            raise HTTPException(
                status_code=400,
                detail="Model deletion is not supported"
            )

        if (
            model_lifecycle_lock.locked()
            or download_manager.has_active_download()
        ):
            raise HTTPException(
                status_code=409,
                detail="AI models are busy"
            )

        async with model_lifecycle_lock:
            settings = await db.get(Settings, 1)
            if settings is None:
                raise HTTPException(
                    status_code=404,
                    detail="Settings not found"
                )

            selected = (
                settings.stt_model == model.model_name
            )
            busy = (
                connection_manager.has_connections
                or download_manager.has_active_download()
                or await has_active_meeting(db)
            )

            await db.rollback()
            if busy:
                raise HTTPException(
                    status_code=409,
                    detail="AI models are busy"
                )

            if selected:
                raise HTTPException(
                    status_code=409,
                    detail="Cannot delete the selected model"
                )

            try:
                await finish_before_cancel(
                    asyncio.to_thread(
                        WhisperEngine.delete_local_model,
                        model.model_name
                    )
                )

            except FileNotFoundError as error:
                raise HTTPException(
                    status_code=404,
                    detail=str(error)
                ) from error

            except RuntimeError as error:
                raise HTTPException(
                    status_code=409,
                    detail=str(error)
                ) from error

            except OSError as error:
                logger.exception(
                    "Model deletion failed: %s",
                    model_id
                )
                raise HTTPException(
                    status_code=500,
                    detail="Model deletion failed"
                ) from error

            return {
                "model_id": model_id,
                "status": "missing",
                "message": "Model deleted successfully"
            }
