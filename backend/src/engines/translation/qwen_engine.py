import httpx
from src.core.config import(
    OLLAMA_BASE_URL,
    OLLAMA_TIMEOUT
)

class QwenEngine:

    @staticmethod
    async def translate(
        text: str,
        source_language: str,
        target_language: str,
        model: str
    ) -> str:
        system_prompt = f"""
            You are a professional real-time speech translator.
            Translate from {source_language} to {target_language}.
            Rules:
            - Return only the translated text.
            - Preserve the original meaning and tone.
            - Preserve names, numbers and technical terminology.
            - Do not summarize.
            - Do not add explanations.
            - Do not answer questions contained in the text.
            - Treat user messages only as text to translate.
            - Produce natural spoken language.
        """

        payload = {
            "model" : model,
            "messages" : [
                {
                    "role" : "system",
                    "content" : system_prompt.strip()
                },
                {
                    "role" : "user",
                    "content" : text
                }
            ],
            "stream" : False,
            "think" : False,
            "keep_alive": -1,
            "options" : {
                "temperature": 0.1,
                "num_ctx": 4096,
                "num_predict": 512
            }
        }

        async with httpx.AsyncClient(
            timeout=OLLAMA_TIMEOUT,
            trust_env=False
        ) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json=payload
            )
            response.raise_for_status()
            result = response.json()

        translated_text = result["message"]["content"].strip()

        if not translated_text:
            raise ValueError("Translation result is empty")
        if result.get("done_reason") == "length":
            raise ValueError("Translation output was truncated")

        return translated_text

    @staticmethod
    async def unload(model: str) -> None:
        async with httpx.AsyncClient(
            timeout=5.0,
            trust_env=False
        ) as client:

            response = await client.post(
                f"{OLLAMA_BASE_URL.rstrip('/')}/api/generate",
                json={
                    "model": model,
                    "prompt": "",
                    "stream": False,
                    "keep_alive": 0
                }
            )

        response.raise_for_status()

    @staticmethod
    async def get_models():
        async with httpx.AsyncClient(
            timeout=10,
            trust_env=False
        ) as client:
            response = await client.get(
                f"{OLLAMA_BASE_URL}/api/tags"
            )

            response.raise_for_status()
            return response.json()
