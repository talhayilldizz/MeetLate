import asyncio
import logging
from uuid import uuid4
from datetime import datetime, timezone
from contextlib import aclosing
from time import monotonic
from src.runtime.model_catalog import ModelCatalog
from src.runtime.model_discovery import ModelDiscovery
from src.runtime.downloads.download_history import DownloadHistory
from src.runtime.downloads.ollama_downloader import OllamaDownloader
from src.runtime.downloads.whisper_downloader import WhisperDownloader
from src.runtime.downloads.piper_downloader import PiperDownloader
from contextlib import aclosing, AsyncExitStack


logger = logging.getLogger(__name__)


class DownloadManager:
    SAVE_INTERVAL = 5.0
    ACTIVE_STATUSES = {
        "pending",
        "downloading",
        "cancelling"
    }
    DOWNLOADERS = {
        "ollama": OllamaDownloader,
        "faster-whisper": WhisperDownloader,
        "piper": PiperDownloader
    }

    def __init__(self):
        self._downloads = {}
        self._task = None
        self._active_id = None
        self._closing = False
        self._task_started = False
        self._lock = asyncio.Lock()

    @staticmethod
    def now() -> str:
        return datetime.now(timezone.utc).isoformat()

    async def startup(self):
        async with self._lock:
            if self.has_active_download():
                raise RuntimeError(
                    "Download manager is already running"
                )

            recovered = (
                await DownloadHistory.recover_interrupted()
            )
            history = await DownloadHistory.get_all()
            self._downloads = {
                item["id"]: item
                for item in reversed(history)
            }
            self._task = None
            self._active_id = None
            self._task_started = False
            self._closing = False
            logger.info(
                "Download manager started. "
                "Recovered %s interrupted downloads",
                recovered
            )

    def get_downloads(self) -> list[dict]:
        return [
            dict(download)
            for download in reversed(
                list(self._downloads.values())
            )
        ]

    def get_download(self, download_id: str) -> dict:
        if download_id not in self._downloads:
            raise KeyError("Download not found")

        return dict(self._downloads[download_id])

    def has_active_download(self) -> bool:
        return (
            self._task is not None
            and not self._task.done()
        )

    async def start_download(
        self,
        model_id: str,
        slot= None
    ) -> dict:
        async with self._lock:
            if self._closing:
                raise RuntimeError(
                    "Application is shutting down"
                )

            if self.has_active_download():
                raise RuntimeError(
                    "Another model download is already running"
                )

            model = ModelCatalog.get_model(model_id)
            downloader = self.DOWNLOADERS.get(
                model.provider
            )

            if downloader is None:
                raise ValueError("Unsupported model provider")

            download_id = str(uuid4())
            download = {
                "id": download_id,
                "model_id": model.id,
                "model_name": model.model_name,
                "provider": model.provider,
                "status": "pending",
                "message": "Preparing download",
                "progress": None,
                "downloaded_bytes": 0,
                "total_bytes": None,
                "started_at": self.now(),
                "completed_at": None,
                "error": None
            }

            # Önce SQLite kaydı oluşturulur.
            await DownloadHistory.create(download)
            self._downloads[download_id] = download
            self._active_id = download_id
            self._task_started = False
            self._task = asyncio.create_task(
                self._run_download(
                    download_id,
                    model,
                    downloader,
                    slot
                )
            )
            return self.get_download(download_id)

    async def _run_download(
        self,
        download_id,
        model,
        downloader,
        slot=None
    ):
        download = self._downloads[download_id]
        self._task_started = True
        last_saved = monotonic()
        stack = AsyncExitStack()

        try:
            if download["status"] == "cancelling":
                raise asyncio.CancelledError
            if slot is not None:
                await stack.enter_async_context(
                    slot()
                )
            ollama_models = None
            if model.provider == "ollama":
                ollama_models = (
                    await ModelDiscovery.get_ollama_models()
                )
            inventory = await asyncio.to_thread(
                ModelDiscovery.check_model,
                model,
                ollama_models
            )
            if inventory["status"] == "installed":
                raise RuntimeError(
                    "Model is already installed"
                )
            if inventory["status"] == "unknown":
                raise RuntimeError(
                    "Model installation status is unknown"
                )
            if inventory["status"] == "incomplete":
                raise RuntimeError(
                    "Incomplete model installation must be repaired"
                )

            download["status"] = "downloading"
            await DownloadHistory.update(download)
            completed = False
            async with aclosing(
                downloader.download(model.model_name)
            ) as stream:
                async for update in stream:
                    for field in (
                        "message",
                        "downloaded_bytes",
                        "total_bytes"
                    ):
                        if field in update:
                            download[field] = update[field]

                    if update.get("status") == "completed":
                        completed = True

                    else:
                        download["progress"] = update.get(
                            "progress"
                        )
                        if (
                            monotonic() - last_saved
                            >= self.SAVE_INTERVAL
                        ):
                            await DownloadHistory.update(
                                download
                            )

                            last_saved = monotonic()

            if not completed:
                raise RuntimeError(
                    "Download ended without confirmation"
                )

            download.update({
                "status": "completed",
                "message": "Model downloaded successfully",
                "progress": 100.0
            })

        except asyncio.CancelledError:
            download.update({
                "status": "cancelled",
                "message": "Download cancelled"
            })

        except Exception as error:
            logger.exception(
                "Model download failed: %s",
                model.id
            )
            download.update({
                "status": "failed",
                "message": "Model download failed",
                "error": str(error)
            })

        finally:
            download["completed_at"] = self.now()
            try:
                await DownloadHistory.update(download)

            except Exception:
                logger.exception(
                    "Could not persist download result: %s",
                    download_id
                )
                download["history_error"] = (
                    "Download history could not be saved"
                )

            finally:
                await stack.aclose()

    def cancel_download(self, download_id: str) -> dict:
        download = self._downloads.get(download_id)
        if download is None:
            raise KeyError("Download not found")

        if (
            self._active_id != download_id
            or not self.has_active_download()
            or download["status"] not in self.ACTIVE_STATUSES
        ):
            raise RuntimeError("Download is not active")

        if download["status"] != "cancelling":
            download.update({
                "status": "cancelling",
                "message": "Cancelling download"
            })
            if self._task_started:
                self._task.cancel()

        return self.get_download(download_id)

    async def shutdown(self):
        async with self._lock:
            self._closing = True
            task = self._task
            if task is not None and not task.done():
                download = self._downloads[self._active_id]
                if download["status"] in self.ACTIVE_STATUSES:
                    self.cancel_download(self._active_id)
                await asyncio.gather(
                    task,
                    return_exceptions=True
                )

            self._task = None
            self._active_id = None
            self._task_started = False


download_manager = DownloadManager()