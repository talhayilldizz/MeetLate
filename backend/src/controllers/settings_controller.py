import json
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.settings import Settings
from src.schemas.settings_schema import SettingsResponse, SettingsUpdate
from src.core.config import REPORTS_DIR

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
        settings = await SettingsController.get_settings(db)

        update_data = data.model_dump(exclude_unset=True)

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

        settings = await SettingsController.get_settings(db)

        settings.source_language = "tr"
        settings.target_language = "en"
        settings.microphone_device = None
        settings.meeting_input_device = None
        settings.speaker_device = None
        settings.virtual_mic_device = None
        settings.llm_model = "qwen3:8b"
        settings.stt_model = "small"
        settings.tts_config_json = "{}"
        settings.output_directory = str(REPORTS_DIR)
        settings.save_transcript = 0
        settings.auto_generate_report = 0
        await db.commit()
        await db.refresh(settings)
        return settings
