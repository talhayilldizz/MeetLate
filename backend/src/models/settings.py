from sqlalchemy import Column, Integer, Text, CheckConstraint

from src.database.base import Base
from src.core.config import REPORTS_DIR
from src.core.config import DEFAULT_TRANSLATION_MODEL


class Settings(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, default=1)

    # Language settings
    source_language = Column(Text, nullable=False, default="tr")
    target_language = Column(Text, nullable=False, default="en")

    # Audio devices
    microphone_device = Column(Text, nullable=True)
    meeting_input_device = Column(Text, nullable=True)
    speaker_device = Column(Text, nullable=True)
    virtual_mic_device = Column(Text, nullable=True)

    # AI models
    llm_model = Column(Text, nullable=False, default=DEFAULT_TRANSLATION_MODEL)
    stt_model = Column(Text, nullable=False, default="small")
    tts_config_json = Column(Text, nullable=False, default="{}")

    # Storage settings
    output_directory = Column(
        Text,
        nullable=False,
        default=lambda: str(REPORTS_DIR)
    )

    # Privacy settings
    save_transcript = Column(Integer, nullable=False, default=0)
    auto_generate_report = Column(Integer, nullable=False, default=0)

    __table_args__ = (
        CheckConstraint(
            "id = 1",
            name="ck_settings_singleton"
        ),
        CheckConstraint(
            "source_language != target_language",
            name="ck_settings_languages"
        ),
        CheckConstraint(
            "save_transcript IN (0, 1)",
            name="ck_settings_save_transcript"
        ),
        CheckConstraint(
            "auto_generate_report IN (0, 1)",
            name="ck_settings_auto_report"
        ),
    )