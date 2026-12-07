import asyncio
import logging

from copy import deepcopy

from src.runtime.model_status import ModelStatus
from src.runtime.model_preloader import ModelPreloader


logger = logging.getLogger(__name__)


class ModelManager:

    def __init__(self):
        self._status = ModelStatus.IDLE
        self._lock = asyncio.Lock()
        self._configuration = None
        self._metrics = None
        self._error = None

    def get_status(self) -> dict:

        return {
            "status": self._status.value,
            "configuration": deepcopy(self._configuration),
            "metrics": deepcopy(self._metrics),
            "error": self._error
        }

    def is_ready_for(
        self,
        stt_model: str,
        llm_model: str,
        source_language: str,
        target_language: str
    ) -> bool:

        configuration = {
            "stt_model": stt_model,
            "llm_model": llm_model,
            "source_language": source_language,
            "target_language": target_language
        }

        return (
            self._status == ModelStatus.READY
            and self._configuration == configuration
        )

    async def prepare(
        self,
        stt_model: str,
        llm_model: str,
        source_language: str,
        target_language: str,
        force: bool = False
    ) -> dict:

        configuration = {
            "stt_model": stt_model,
            "llm_model": llm_model,
            "source_language": source_language,
            "target_language": target_language
        }

        async with self._lock:

            if not force and self.is_ready_for(
                **configuration
            ):

                return {
                    **self.get_status(),
                    "cached": True
                }

            self._status = ModelStatus.LOADING
            self._configuration = configuration
            self._metrics = None
            self._error = None

            logger.info("Preparing local AI models")

            try:

                result = await ModelPreloader.prepare(
                    **configuration
                )

                self._metrics = result["metrics"]
                self._status = ModelStatus.READY

                logger.info("All AI models are ready")

                return {
                    **self.get_status(),
                    "cached": False
                }

            except asyncio.CancelledError:

                self._status = ModelStatus.IDLE
                raise

            except Exception:

                self._status = ModelStatus.FAILED
                self._error = "Model preparation failed"

                logger.exception(
                    "Model preparation failed"
                )

                raise


model_manager = ModelManager()