from io import BytesIO
from threading import Lock
import wave
from piper import PiperVoice, SynthesisConfig
from src.core.config import (
    TTS_MODELS_DIR,
    TTS_DEVICE
)

class PiperEngine:
    _voices = {}
    _lock = Lock()

    DEFAULT_VOICES = {
        "tr": "tr_TR-dfki-medium",
        "en": "en_US-lessac-medium"
    }

    @classmethod
    def load_voice(cls, language: str):
        if language not in cls.DEFAULT_VOICES:
            raise ValueError("Unsupported TTS language")

        voice_name = cls.DEFAULT_VOICES[language]

        if voice_name in cls._voices:
            return cls._voices[voice_name]

        model_path = TTS_MODELS_DIR / f"{voice_name}.onnx"
        config_path = TTS_MODELS_DIR / f"{voice_name}.onnx.json"

        if not model_path.is_file():
            raise FileNotFoundError(
                f"TTS model not installed: {voice_name}"
            )

        if not config_path.is_file():
            raise FileNotFoundError(
                f"TTS model configuration not found: {voice_name}"
            )

        voice = PiperVoice.load(
            str(model_path),
            config_path=str(config_path),
            use_cuda=(TTS_DEVICE == "cuda")
        )

        cls._voices[voice_name] = voice

        return voice

    @classmethod
    def synthesize(
        cls,
        text: str,
        language: str,
        speed: float = 1.0
    ) -> bytes:

        if not text.strip():
            raise ValueError("Text cannot be empty")

        if not 0.5 <= speed <= 2.0:
            raise ValueError("Invalid speech speed")

        with cls._lock:
            voice = cls.load_voice(language)
            config = SynthesisConfig(
                length_scale=1.0 / speed
            )

            buffer = BytesIO()

            with wave.open(buffer, "wb") as wav_file:

                voice.synthesize_wav(
                    text,
                    wav_file,
                    syn_config=config
                )

            audio_bytes = buffer.getvalue()

        return audio_bytes