import json
import httpx
from collections.abc import AsyncIterator
from src.core.config import DEFAULT_TRANSLATION_MODEL, OLLAMA_BASE_URL, OLLAMA_TIMEOUT


class TranslateGemmaEngine:
    DEFAULT_MODEL = DEFAULT_TRANSLATION_MODEL
    LANGUAGES = {
        "tr": "Turkish",
        "en": "English",
        "de": "German",
        "fr": "French",
        "es": "Spanish",
        "it": "Italian",
        "ru": "Russian",
        "ar": "Arabic",
        "zh": "Chinese",
        "ja": "Japanese",
        "ko": "Korean"
    }

    @classmethod
    def _build_prompt(
        cls,
        text: str,
        source_language: str,
        target_language: str
    ) -> str:
        if not text.strip():
            raise ValueError("Translation text is empty")

        if source_language == target_language:
            raise ValueError("Languages must be different")

        if(
            source_language not in cls.LANGUAGES
            or
            target_language not in cls.LANGUAGES
        ):
            raise ValueError("Unsupported language")

        source = cls.LANGUAGES[source_language]
        target = cls.LANGUAGES[target_language]

        return (
            f"You are a professional "
            f"{source} ({source_language}) to "
            f"{target} ({target_language}) translator. "
            f"Preserve the meaning, tone and nuances of the input "
            f"using natural {target} grammar and vocabulary. "
            f"Output the translation alone, with no commentary.\n"
            f"Translate this {source} text "
            f"into {target}:\n\n\n{text}"
        )

    @classmethod
    def _build_payload(
        cls,
        text: str,
        source_language: str,
        target_language: str,
        model: str,
        stream: bool = False
    ) -> dict:
        return {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": cls._build_prompt(
                        text,
                        source_language,
                        target_language
                    )
                }
            ],
            "stream": stream,
            "keep_alive": -1,
            "options": {
                "temperature": 0.1,
                "num_ctx": 4096,
                "num_predict": 512
            }
        }

    @classmethod
    async def translate(
        cls,
        text: str,
        source_language: str,
        target_language: str,
        model: str = DEFAULT_MODEL
    ) -> str:
        payload = cls._build_payload(
            text,
            source_language,
            target_language,
            model
        )

        async with httpx.AsyncClient(
            timeout=OLLAMA_TIMEOUT,
            trust_env=False
        ) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL.rstrip('/')}/api/chat",
                json=payload
            )

            response.raise_for_status()
            result = response.json()

        if result.get("error"):
            raise RuntimeError(result["error"])

        if result.get("done_reason") == "length":
            raise RuntimeError("Translation truncated")

        translated_text = (
            result.get("message", {})
            .get("content", "")
            .strip()
        )

        if not translated_text:
            raise ValueError("Translation is empty")

        return translated_text


    @classmethod
    async def translate_stream(
        cls,
        text: str,
        source_language: str,
        target_language: str,
        model: str = DEFAULT_MODEL
    ) -> AsyncIterator[str]:

        payload = cls._build_payload(
            text,
            source_language,
            target_language,
            model,
            stream=True
        )

        completed = False
        has_text = False

        async with httpx.AsyncClient(
            timeout=OLLAMA_TIMEOUT,
            trust_env=False
        ) as client:

            async with client.stream(
                "POST",
                f"{OLLAMA_BASE_URL.rstrip('/')}/api/chat",
                json=payload
            ) as response:

                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    result = json.loads(line)

                    if result.get("error"):
                        raise RuntimeError(result["error"])

                    if result.get("done_reason") == "length":
                        raise RuntimeError("Translation truncated")

                    chunk = result.get(
                        "message", {}
                    ).get("content", "")

                    if chunk:
                        if chunk.strip():
                            has_text = True

                        yield chunk

                    if result.get("done"):
                        completed = True
                        break

        if not completed:
            raise RuntimeError("Translation stream incomplete")

        if not has_text:
            raise ValueError("Translation is empty")
