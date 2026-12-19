import asyncio
import logging

from copy import deepcopy

from src.agents.agent_config import AgentConfig
from src.core.config import DEFAULT_TRANSLATION_MODEL
from src.engines.llm.ollama_engine import OllamaEngine
from src.runtime.task_cleanup import finish_before_cancel

from src.runtime.model_status import ModelStatus
from src.runtime.model_preloader import ModelPreloader
from src.engines.translation.translation_engine import TranslationEngine


logger = logging.getLogger(__name__)


class ModelManager:

    def __init__(self):
        self._status = ModelStatus.IDLE
        self._lock = asyncio.Lock()
        self._configuration = None
        self._metrics = None
        self._error = None
        self.startup()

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

        configuration = self._configuration
        # Preloading warms both languages and both translation directions.
        return (
            self.is_translation_ready(llm_model)
            and configuration["stt_model"] == stt_model
            and {
                configuration["source_language"], configuration["target_language"]
            } == {source_language, target_language}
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

            if self._closing:
                raise RuntimeError("Application is shutting down")

            if (
                not force
                and self._status == ModelStatus.READY
                and self._configuration == configuration
            ):

                return {
                    **self.get_status(),
                    "cached": True
                }

            self._set_status(ModelStatus.LOADING)
            try:
                if llm_model != DEFAULT_TRANSLATION_MODEL:
                    raise ValueError("Unsupported translation model")

                # Startup and retry after a failed agent unload must both
                # confirm that Qwen is gone before any translation warm-up.
                await self._release_agent()
                if self._closing:
                    raise asyncio.CancelledError

                self._configuration = configuration
                result = await ModelPreloader.prepare(**configuration)
                if result["status"] != ModelStatus.READY.value:
                    raise RuntimeError("Model warm-up did not complete")
                if self._closing:
                    raise asyncio.CancelledError
                self._metrics = result["metrics"]
                self._status = ModelStatus.READY
                logger.info("All AI models are ready")
                return {**self.get_status(), "cached": False}

            except asyncio.CancelledError:
                self._set_status(ModelStatus.IDLE)
                raise
            except Exception:
                self._set_status(ModelStatus.FAILED, "Model preparation failed")
                logger.exception("Model preparation failed")
                raise

    def _set_status(self, status: ModelStatus, error: str | None = None) -> None:
        self._status = status
        self._metrics = None
        self._error = error

    def is_translation_ready(self, model: str) -> bool:
        return (
            not self._closing
            and self._status == ModelStatus.READY
            and self._configuration is not None
            and self._configuration["llm_model"] == model
        )

    async def _release_agent(self) -> None:
        if self._agent_model is not None:
            await finish_before_cancel(OllamaEngine.unload(model=self._agent_model))
            self._agent_model = None

    async def _release_translation(self) -> None:
        await finish_before_cancel(
            TranslationEngine.unload(model=DEFAULT_TRANSLATION_MODEL)
        )
        self._configuration = None

    async def begin_report(self, agent_model: str) -> None:
        """Caller holds model_lifecycle_lock through end_report."""
        async with self._lock:
            self._set_status(ModelStatus.UNLOADING)
            # A report can be scheduled even after a failed startup.
            try:
                await self._release_translation()
            except (Exception, asyncio.CancelledError):
                self._set_status(ModelStatus.FAILED, "Translation model unload failed")
                raise
            self._agent_model = agent_model
            self._set_status(ModelStatus.IDLE)

    async def end_report(self) -> None:
        async with self._lock:
            self._set_status(ModelStatus.UNLOADING)
            try:
                await self._release_agent()
            except (Exception, asyncio.CancelledError):
                self._set_status(ModelStatus.FAILED, "Agent model unload failed")
                raise
            self._set_status(ModelStatus.IDLE)

    def startup(self) -> None:
        self._closing = False
        self._agent_model = AgentConfig().model

    def begin_shutdown(self) -> None:
        self._closing = True

    async def shutdown(self) -> None:
        self.begin_shutdown()
        async with self._lock:
            self._set_status(ModelStatus.UNLOADING)
            try:
                await self._release_agent()
                if self._configuration is not None:
                    await self._release_translation()
            except Exception:
                self._set_status(ModelStatus.FAILED, "Model unloading failed")
                logger.exception("Model unloading failed")
            else:
                self._set_status(ModelStatus.IDLE)


model_manager = ModelManager()
