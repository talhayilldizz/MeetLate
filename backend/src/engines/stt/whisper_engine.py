from io import BytesIO
from threading import Lock
from time import perf_counter
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio
from src.core.config import (
    STT_MODEL_DIR,
    STT_DEVICE,
    STT_COMPUTE_TYPE,
    STT_CPU_THREADS
)
import shutil

class WhisperEngine:
    _model = None
    _model_name = None
    _lock = Lock()

    SUPPORTED_MODELS = {
        "tiny",
        "base",
        "small",
        "medium",
        "large-v3",
        "turbo"
    }

    @classmethod
    def load_model(
        cls,
        model_name: str
    ):
        if model_name not in cls.SUPPORTED_MODELS:
            raise ValueError("Unsupported Whisper model")


        if cls._model is not None and cls._model_name == model_name:
            return cls._model

        model_path = STT_MODEL_DIR / model_name
        if not model_path.is_dir():
            raise FileNotFoundError(
                f"Whisper model not installed: {model_name}"
            )

        cls._model = WhisperModel(
            str(model_path),
            device=STT_DEVICE,
            compute_type=STT_COMPUTE_TYPE,
            cpu_threads=STT_CPU_THREADS,
            local_files_only=True
        )
        cls._model_name = model_name
        return cls._model

    @classmethod
    def transcribe(
        cls,
        audio_bytes: bytes,
        language: str,
        model_name: str = "small"
    ):
        start_time = perf_counter()
        audio = decode_audio(
            BytesIO(audio_bytes),
            sampling_rate=16000
        )

        if len(audio) == 0:
            raise ValueError("Audio is empty")

        if len(audio) / 16000 > 60:
            raise ValueError(
                "Test audio cannot exceed 60 seconds"
            )

        with cls._lock:
            model = cls.load_model(model_name)

            segments, info = model.transcribe(
                audio,
                language=language,
                task="transcribe",
                beam_size= 1 if model_name == "medium" else 3,
                temperature=0.0,
                condition_on_previous_text=False,
                vad_filter=False
            )

            results = []

            for segment in segments:
                segment_text = segment.text.strip()
                if not segment_text:
                    continue
                results.append({
                    "start_ms": round(segment.start * 1000),
                    "end_ms": round(segment.end * 1000),
                    "text": segment_text
                })

        full_text = " ".join(
            segment["text"]
            for segment in results
        )

        latency_ms = (
            perf_counter() - start_time
        ) * 1000

        return {
            "text": full_text,
            "language": info.language,
            "model": model_name,
            "duration_ms": round(info.duration * 1000),
            "speech_duration_ms": round(
                info.duration_after_vad * 1000
            ),
            "latency_ms": round(latency_ms, 2),
            "segments": results
        }

    @classmethod
    def delete_local_model(cls, model_name: str) -> None:
        if model_name not in cls.SUPPORTED_MODELS:
            raise ValueError("Unsupported Whisper model")

        with cls._lock:
            if (
                cls._model is not None
                and cls._model_name == model_name
            ):
                raise RuntimeError(
                    "Cannot delete a loaded model"
                )

            model_path = STT_MODEL_DIR / model_name
            if model_path.is_symlink():
                raise RuntimeError(
                    "Cannot delete a symbolic link"
                )

            if not model_path.exists():
                raise FileNotFoundError(
                    "Model is not installed"
                )

            if not model_path.is_dir():
                raise RuntimeError(
                    "Invalid model directory"
                )

            shutil.rmtree(model_path)