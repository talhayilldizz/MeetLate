import asyncio
import logging
import httpx
from pathlib import Path
from src.core.config import (
    STT_MODEL_DIR,
    TTS_MODELS_DIR
)
from src.runtime.model_catalog import ModelCatalog
from src.schemas.model_schema import (
    ModelCatalogItem,
    ModelInventoryItem
)
from src.engines.translation.qwen_engine import QwenEngine

logger = logging.getLogger(__name__)

class ModelDiscovery:
    @staticmethod
    async def get_ollama_models() -> dict | None:
        try:
            response = await QwenEngine.get_models()
            if not isinstance(response, dict):
                raise ValueError("Invalid Ollama response")

            models = response.get("models")

            if not isinstance(models, list):
                raise ValueError("Invalid Ollama model list")

            installed = {}

            for model in models:
                if not isinstance(model, dict):
                    raise ValueError("Invalid model entry")

                name = model.get("name") or model.get("model")
                if not isinstance(name, str) or not name:
                    raise ValueError("Invalid model name")

                installed[name] = model
            return installed

        except (httpx.HTTPError, ValueError):
            logger.warning(
                "Could not discover Ollama models"
            )
            return None

    @staticmethod
    def get_directory_size(path: Path) -> int:

        return sum(
            file.stat().st_size
            for file in path.rglob("*")
            if file.is_file()
        )

    @staticmethod
    def is_valid_file(path: Path) -> bool:

        return (
            path.is_file()
            and path.stat().st_size > 0
        )

    @classmethod
    def check_whisper(
        cls,
        model_name: str
    ) -> dict:
        path = STT_MODEL_DIR / model_name
        if not path.exists():
            return {
                "status": "missing",
                "size_bytes": None
            }

        if not path.is_dir():
            return {
                "status": "incomplete",
                "size_bytes": None
            }

        required_files = [
            path / "model.bin",
            path / "config.json",
            path / "tokenizer.json"
        ]

        installed = all(
            cls.is_valid_file(file)
            for file in required_files
        )

        return {
            "status": (
                "installed" if installed
                else "incomplete"
            ),
            "size_bytes": cls.get_directory_size(path)
        }

    @classmethod
    def check_piper(
        cls,
        model_name: str
    ) -> dict:
        files = [
            TTS_MODELS_DIR / f"{model_name}.onnx",
            TTS_MODELS_DIR / f"{model_name}.onnx.json"
        ]

        existing_files = [
            file for file in files
            if file.is_file()
        ]

        if not any(file.exists() for file in files):
            return {
                "status": "missing",
                "size_bytes": None
            }

        installed = all(
            cls.is_valid_file(file)
            for file in files
        )

        return {
            "status": (
                "installed" if installed
                else "incomplete"
            ),
            "size_bytes": sum(
                file.stat().st_size
                for file in existing_files
            )
        }

    @staticmethod
    def check_ollama(
        model_name: str,
        installed_models: dict | None
    ) -> dict:
        if installed_models is None:
            return {
                "status": "unknown",
                "size_bytes": None
            }

        model = installed_models.get(model_name)

        if model is None:
            return {
                "status": "missing",
                "size_bytes": None
            }

        size = model.get("size")
        if type(size) is not int or size < 0:
            size = None

        return {
            "status": "installed",
            "size_bytes": size
        }

    @classmethod
    def check_model(
        cls,
        model: ModelCatalogItem,
        installed_models: dict | None
    ) -> dict:
        try:
            if model.provider == "ollama":
                return cls.check_ollama(
                    model.model_name,
                    installed_models
                )

            if model.provider == "faster-whisper":
                return cls.check_whisper(
                    model.model_name
                )

            if model.provider == "piper":
                return cls.check_piper(
                    model.model_name
                )

        except OSError:

            logger.warning(
                "Could not inspect model: %s",
                model.id
            )

        return {
            "status": "unknown",
            "size_bytes": None
        }

    @classmethod
    async def get_inventory(
        cls,
        stt_model: str,
        llm_model: str,
        source_language: str,
        target_language: str
    ) -> list[ModelInventoryItem]:
        catalog = ModelCatalog.get_models()
        ollama_models = await cls.get_ollama_models()
        results = []

        for model in catalog:
            state = await asyncio.to_thread(
                cls.check_model,
                model,
                ollama_models
            )
            selected = False

            if model.category == "stt":
                selected = model.model_name == stt_model

            elif model.category == "translation":
                selected = model.model_name == llm_model

            elif model.category == "agent":
                selected = model.required

            elif model.category == "tts":
                selected = model.language in {
                    source_language,
                    target_language
                }

            results.append(
                ModelInventoryItem(
                    **model.model_dump(),
                    **state,
                    selected=selected
                )
            )

        return results