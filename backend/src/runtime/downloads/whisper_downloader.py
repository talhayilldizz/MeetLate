import asyncio
import os
import shutil
import sys
import tempfile
from pathlib import Path
from collections.abc import AsyncIterator
from src.core.config import STT_MODEL_DIR
from src.runtime.model_catalog import ModelCatalog
from src.runtime.model_discovery import ModelDiscovery
from textwrap import dedent


class WhisperDownloader:
    @staticmethod
    def validate_files(path: Path) -> None:
        required_files = [
            "model.bin",
            "config.json",
            "tokenizer.json"
        ]

        for filename in required_files:
            if not ModelDiscovery.is_valid_file(
                path / filename
            ):
                raise RuntimeError(
                    f"Missing or empty model file: {filename}"
                )

        if not any(
            ModelDiscovery.is_valid_file(file)
            for file in path.glob("vocabulary.*")
        ):
            raise RuntimeError("Missing vocabulary file")

    @staticmethod
    def get_downloaded_size(path: Path) -> int:
        return sum(
            file.stat().st_size
            for file in path.iterdir()
            if file.is_file()
        )

    @classmethod
    async def download(
        cls,
        model_name: str
    ) -> AsyncIterator[dict]:
        if model_name not in ModelCatalog.STT_MODELS:
            raise ValueError("Unsupported Whisper model")

        STT_MODEL_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        target_path = STT_MODEL_DIR / model_name

        if os.path.lexists(target_path):
            raise FileExistsError(
                f"Model directory already exists: {model_name}"
            )

        staging_dir = STT_MODEL_DIR / ".downloads"
        staging_dir.mkdir(
            parents=True,
            exist_ok=True
        )
        temp_path = Path(
            tempfile.mkdtemp(
                prefix=f"{model_name}-",
                dir=staging_dir
            )
        )

        process = None
        env = os.environ.copy()
        env.update({
            "HF_HUB_OFFLINE": "0",
            "TRANSFORMERS_OFFLINE": "0",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"
        })

        download_script = dedent("""
            import sys
            from faster_whisper.utils import download_model

            download_model(
                sys.argv[1],
                output_dir=sys.argv[2],
                local_files_only=False
            )
        """).strip()

        try:
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                download_script,
                model_name,
                str(temp_path.resolve()),
                env=env
            )

            while True:
                try:
                    await asyncio.wait_for(
                        process.wait(),
                        timeout=1.0
                    )

                    break

                except asyncio.TimeoutError:
                    downloaded_bytes = await asyncio.to_thread(
                        cls.get_downloaded_size,
                        temp_path
                    )

                    yield {
                        "status": "downloading",
                        "message": "Downloading Whisper model",
                        "progress": None,
                        "downloaded_bytes": downloaded_bytes,
                        "total_bytes": None
                    }

            if process.returncode != 0:
                raise RuntimeError(
                    "Whisper model download failed"
                )

            cls.validate_files(temp_path)

            size_bytes = await asyncio.to_thread(
                cls.get_downloaded_size,
                temp_path
            )

            if os.path.lexists(target_path):
                raise FileExistsError(
                    "Target model directory already exists"
                )

            temp_path.rename(target_path)

        finally:
            if process is not None:
                if process.returncode is None:
                    try:
                        process.kill()
                    except ProcessLookupError:
                        pass

                    await process.wait()

            if temp_path.exists():
                shutil.rmtree(temp_path)

        yield {
            "status": "completed",
            "message": "Whisper model downloaded successfully",
            "progress": 100.0,
            "downloaded_bytes": size_bytes,
            "total_bytes": size_bytes
        }