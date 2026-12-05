from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class SettingsResponse(BaseModel):
    id: int
    source_language: str
    target_language: str
    microphone_device: str | None
    meeting_input_device: str | None
    speaker_device: str | None
    virtual_mic_device: str | None
    llm_model: str
    stt_model: str
    tts_config_json: str
    output_directory: str
    save_transcript: Literal[0, 1]
    auto_generate_report: Literal[0, 1]
    model_config = ConfigDict(from_attributes=True)

class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_language: str | None = Field(None, min_length=2)
    target_language: str | None = Field(None, min_length=2)
    microphone_device: str | None = None
    meeting_input_device: str | None = None
    speaker_device: str | None = None
    virtual_mic_device: str | None = None
    llm_model: str | None = Field(None, min_length=1)
    stt_model: str | None = Field(None, min_length=1)
    tts_config_json: str | None = None
    output_directory: str | None = Field(None, min_length=1)
    save_transcript: Literal[0, 1] | None = None
    auto_generate_report: Literal[0, 1] | None = None