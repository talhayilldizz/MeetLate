import asyncio
import json
import logging
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.settings import Settings
from src.schemas.settings_schema import SettingsUpdate
from src.core.config import (
    REPORTS_DIR,
    DEFAULT_TRANSLATION_MODEL
)
from src.runtime.connection_manager import connection_manager
from src.runtime.model_manager import model_manager
from src.runtime.model_catalog import ModelCatalog
from src.runtime.model_discovery import ModelDiscovery
from src.runtime.task_cleanup import finish_before_cancel
from src.runtime.downloads.download_manager import download_manager
from src.runtime.model_lifecycle import (
    has_active_meeting,
    model_lifecycle_lock,
    translation_configuration
)

logger = logging.getLogger(__name__)

class SettingsController:
    @staticmethod
    async def get_settings(db: AsyncSession):
        settings = await db.get(Settings, 1)
        if settings is None:
            raise HTTPException(
                status_code=404,
                detail="Settings not found"
            )
        return settings

    @staticmethod
    async def update_settings(
        db: AsyncSession,
        data: SettingsUpdate
    ):

        update_data = data.model_dump(
            exclude_unset=True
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
            if download_manager.has_active_download():

                raise HTTPException(
                    status_code=409,
                    detail="Model download is in progress"
                )
            return await finish_before_cancel(
                SettingsController._update(
                    db,
                    update_data
                )
            )

    @staticmethod
    async def _update(
        db: AsyncSession,
        update_data: dict
    ):

        settings = await SettingsController.get_settings(db)

        nullable_fields = {
            "microphone_device",
            "meeting_input_device",
            "speaker_device",
            "virtual_mic_device"
        }

        for key, value in update_data.items():

            if value is None and key not in nullable_fields:

                raise HTTPException(
                    status_code=400,
                    detail=f"{key} cannot be null"
                )

        old_configuration = translation_configuration(
            settings
        )

        new_configuration = {
            key: update_data.get(key, value)
            for key, value in old_configuration.items()
        }

        configuration_changed = (
            old_configuration != new_configuration
        )

        # Language validation
        if (
            new_configuration["source_language"]
            == new_configuration["target_language"]
        ):

            raise HTTPException(
                status_code=400,
                detail="Source and target languages must be different"
            )

        # Translation model validation
        if (
            new_configuration["llm_model"]
            != DEFAULT_TRANSLATION_MODEL
        ):

            raise HTTPException(
                status_code=400,
                detail="Unsupported translation model"
            )

        # Whisper model validation
        if (
            new_configuration["stt_model"]
            not in ModelCatalog.STT_MODELS
        ):

            raise HTTPException(
                status_code=400,
                detail="Unsupported Whisper model"
            )

        # TTS configuration validation
        if "tts_config_json" in update_data:

            try:

                tts_config = json.loads(
                    update_data["tts_config_json"]
                )

                if not isinstance(tts_config, dict):
                    raise ValueError()

            except ValueError:

                raise HTTPException(
                    status_code=400,
                    detail="Invalid TTS JSON configuration"
                )

        save_transcript = update_data.get(
            "save_transcript",
            settings.save_transcript
        )

        auto_generate_report = update_data.get(
            "auto_generate_report",
            settings.auto_generate_report
        )

        if auto_generate_report == 1 and save_transcript == 0:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Transcript saving must be enabled "
                    "for automatic reports"
                )
            )

        # Model veya dil değişmiyorsa normal güncelleme
        if not configuration_changed:

            for key, value in update_data.items():
                setattr(settings, key, value)

            await db.commit()
            await db.refresh(settings)

            return settings

        # Aktif toplantı kontrolü
        busy = (
            connection_manager.has_connections
            or await has_active_meeting(db)
        )

        if busy:

            raise HTTPException(
                status_code=409,
                detail="Cannot change model configuration during a meeting"
            )

        # Preload boyunca DB transaction açık kalmasın.
        await db.rollback()

        # Yeni modelin kurulum durumunu kontrol et.
        try:

            inventory = await asyncio.to_thread(
                ModelDiscovery.check_whisper,
                new_configuration["stt_model"]
            )

        except OSError as error:

            raise HTTPException(
                status_code=503,
                detail="Could not inspect Whisper model"
            ) from error

        if inventory["status"] != "installed":

            raise HTTPException(
                status_code=409,
                detail="Selected Whisper model is not installed"
            )

        # Önce yeni modelleri hazırla, sonra DB'ye kaydet.
        try:

            result = await model_manager.prepare(
                **new_configuration
            )

            if result["status"] != "ready":

                raise RuntimeError(
                    "New model configuration is not ready"
                )

            settings = await SettingsController.get_settings(db)

            for key, value in update_data.items():
                setattr(settings, key, value)

            await db.commit()

        except (Exception, asyncio.CancelledError) as error:

            await db.rollback()

            logger.exception(
                "Model configuration update failed"
            )

            try:

                result = await model_manager.prepare(
                    **old_configuration,
                    force=True
                )

                if result["status"] != "ready":

                    raise RuntimeError(
                        "Previous configuration is not ready"
                    )

            except (Exception, asyncio.CancelledError):

                logger.exception(
                    "Previous model restoration failed"
                )

                if isinstance(error, asyncio.CancelledError):
                    raise error

                raise HTTPException(
                    status_code=503,
                    detail=(
                        "Model change failed and previous "
                        "model could not be restored"
                    )
                ) from error

            if isinstance(error, asyncio.CancelledError):
                raise

            raise HTTPException(
                status_code=500,
                detail=(
                    "Model change failed. "
                    "Previous configuration restored"
                )
            ) from error

        await db.refresh(settings)

        return settings

    @staticmethod
    async def reset_settings(db: AsyncSession):

        return await SettingsController.update_settings(
            db,
            SettingsUpdate(
                source_language="tr",
                target_language="en",
                microphone_device=None,
                meeting_input_device=None,
                speaker_device=None,
                virtual_mic_device=None,
                llm_model=DEFAULT_TRANSLATION_MODEL,
                stt_model="small",
                tts_config_json="{}",
                output_directory=str(REPORTS_DIR),
                save_transcript=0,
                auto_generate_report=0
            )
        )