import json
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.settings import Settings
from src.runtime.connection_manager import connection_manager
from src.runtime.model_lifecycle import has_active_meeting, model_lifecycle_lock
from src.schemas.settings_schema import SettingsUpdate
from src.core.config import (
    REPORTS_DIR,
    DEFAULT_TRANSLATION_MODEL
)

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
        update_data = data.model_dump(exclude_unset=True)
        if {"llm_model", "stt_model"} & update_data.keys():
            async with model_lifecycle_lock:
                return await SettingsController._update(db, update_data)
        return await SettingsController._update(db, update_data)

    @staticmethod
    async def _update(db: AsyncSession, update_data: dict):
        settings = await SettingsController.get_settings(db)
        if any(
            key in update_data and update_data[key] != getattr(settings, key)
            for key in ("llm_model", "stt_model")
        ):
            if connection_manager.has_connections or await has_active_meeting(db):
                raise HTTPException(
                    status_code=409, detail="Cannot change models during a meeting"
                )
            if "llm_model" in update_data and update_data["llm_model"] != DEFAULT_TRANSLATION_MODEL:
                raise HTTPException(status_code=400, detail="Unsupported translation model")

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

        source_language = update_data.get(
            "source_language",
            settings.source_language
        )

        target_language = update_data.get(
            "target_language",
            settings.target_language
        )

        if source_language == target_language:
            raise HTTPException(
                status_code=400,
                detail="Source and target languages must be different"
            )

        # TTS JSON kontrolü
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
                detail="Transcript saving must be enabled for automatic reports"
            )

        for key, value in update_data.items():
            setattr(settings, key, value)

        await db.commit()
        await db.refresh(settings)

        return settings

    @staticmethod
    async def reset_settings(db: AsyncSession):
        return await SettingsController.update_settings(db, SettingsUpdate(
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
        ))
