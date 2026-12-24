import json
import os
import tempfile
import httpx
from pathlib import Path
from collections.abc import AsyncIterator
from src.core.config import TTS_MODELS_DIR


class PiperDownloader:
    BASE_URL = (
        "https://huggingface.co/"
        "rhasspy/piper-voices/resolve/main"
    )

    VOICE_PATHS = {
        "tr_TR-dfki-medium": "tr/tr_TR/dfki/medium",
        "en_US-lessac-medium": "en/en_US/lessac/medium"
    }

    @classmethod
    async def download(
        cls,
        model_name: str
    ) -> AsyncIterator[dict]:
        if model_name not in cls.VOICE_PATHS:
            raise ValueError("Unsupported Piper voice")

        TTS_MODELS_DIR.mkdir(
            parents=True,
            exist_ok=True
        )
        filenames = [
            f"{model_name}.onnx.json",
            f"{model_name}.onnx"
        ]
        targets = [
            TTS_MODELS_DIR / filename
            for filename in filenames
        ]

        if any(os.path.lexists(path) for path in targets):
            raise FileExistsError(
                "Piper model files already exist"
            )

        staging_dir = TTS_MODELS_DIR / ".downloads"
        staging_dir.mkdir(
            parents=True,
            exist_ok=True
        )
        downloaded_bytes = 0
        timeout = httpx.Timeout(
            connect=15.0,
            read=120.0,
            write=30.0,
            pool=10.0
        )

        with tempfile.TemporaryDirectory(
            prefix=f"{model_name}-",
            dir=staging_dir
        ) as directory:
            temp_path = Path(directory)
            async with httpx.AsyncClient(
                timeout=timeout,
                follow_redirects=True,
                trust_env=False,
                headers={"Accept-Encoding": "identity"}
            ) as client:

                for filename in filenames:
                    url = (
                        f"{cls.BASE_URL}/"
                        f"{cls.VOICE_PATHS[model_name]}/"
                        f"{filename}"
                    )

                    destination = temp_path / filename
                    async with client.stream(
                        "GET",
                        url
                    ) as response:
                        response.raise_for_status()
                        content_length = response.headers.get(
                            "content-length"
                        )
                        expected_size = (
                            int(content_length)
                            if content_length is not None
                            else None
                        )
                        file_bytes = 0
                        with destination.open("wb") as file:
                            async for chunk in response.aiter_raw(
                                chunk_size=1024 * 1024
                            ):
                                file.write(chunk)
                                file_bytes += len(chunk)
                                downloaded_bytes += len(chunk)
                                yield {
                                    "status": "downloading",
                                    "message": (
                                        f"Downloading {filename}"
                                    ),
                                    "progress": None,
                                    "downloaded_bytes": downloaded_bytes,
                                    "total_bytes": None
                                }

                        if file_bytes == 0:
                            raise RuntimeError(
                                f"Empty file: {filename}"
                            )

                        if (
                            expected_size is not None
                            and file_bytes != expected_size
                        ):
                            raise RuntimeError(
                                f"Incomplete file: {filename}"
                            )

            config_path = (
                temp_path / f"{model_name}.onnx.json"
            )

            config = json.loads(
                config_path.read_text(encoding="utf-8")
            )

            if not isinstance(config, dict):

                raise RuntimeError(
                    "Invalid Piper configuration"
                )

            audio = config.get("audio")

            if (
                not isinstance(audio, dict)
                or not isinstance(
                    audio.get("sample_rate"), int
                )
                or audio["sample_rate"] <= 0
            ):
                raise RuntimeError(
                    "Invalid Piper sample rate"
                )

            if any(
                os.path.lexists(path)
                for path in targets
            ):
                raise FileExistsError(
                    "Target Piper files already exist"
                )

            published = []

            try:
                for filename in filenames:
                    source = temp_path / filename
                    target = TTS_MODELS_DIR / filename
                    source.rename(target)
                    published.append(target)

            except Exception:
                for path in published:
                    path.unlink(missing_ok=True)
                raise

        yield {
            "status": "completed",
            "message": "Piper voice downloaded successfully",
            "progress": 100.0,
            "downloaded_bytes": downloaded_bytes,
            "total_bytes": downloaded_bytes
        }