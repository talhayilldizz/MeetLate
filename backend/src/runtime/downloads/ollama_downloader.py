import json
import httpx
from collections.abc import AsyncIterator
from src.core.config import OLLAMA_BASE_URL


class OllamaDownloader:
    @staticmethod
    async def download(
        model_name: str
    ) -> AsyncIterator[dict]:
        layers = {}
        completed = False

        timeout = httpx.Timeout(
            connect=10.0,
            read=120.0,
            write=30.0,
            pool=10.0
        )

        async with httpx.AsyncClient(
            timeout=timeout,
            trust_env=False
        ) as client:
            async with client.stream(
                "POST",
                f"{OLLAMA_BASE_URL.rstrip('/')}/api/pull",
                json={
                    "model": model_name,
                    "stream": True
                }
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue

                    data = json.loads(line)

                    if data.get("error"):
                        raise RuntimeError(data["error"])

                    status = data.get("status", "unknown")
                    digest = data.get("digest")
                    total = data.get("total")
                    downloaded = data.get("completed", 0)

                    if (
                        digest
                        and isinstance(total, int)
                        and total > 0
                    ):
                        layers[digest] = {
                            "total": total,
                            "completed": max(
                                0,
                                min(downloaded, total)
                            )
                        }

                    total_bytes = sum(
                        layer["total"]
                        for layer in layers.values()
                    )

                    downloaded_bytes = sum(
                        layer["completed"]
                        for layer in layers.values()
                    )

                    progress = None

                    if total_bytes > 0:
                        progress = min(
                            99.9,
                            round(
                                downloaded_bytes
                                / total_bytes * 100,
                                2
                            )
                        )

                    if status == "success":
                        completed = True

                        yield {
                            "status": "completed",
                            "message": status,
                            "progress": 100.0,
                            "downloaded_bytes": (
                                total_bytes or None
                            ),
                            "total_bytes": (
                                total_bytes or None
                            )
                        }

                        break

                    yield {
                        "status": "downloading",
                        "message": status,
                        "progress": progress,
                        "downloaded_bytes": downloaded_bytes,
                        "total_bytes": total_bytes or None
                    }

        if not completed:
            raise RuntimeError(
                "Ollama download stream ended unexpectedly"
            )