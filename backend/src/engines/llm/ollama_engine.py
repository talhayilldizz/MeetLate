import json
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from src.core.config import (
    OLLAMA_BASE_URL,
    OLLAMA_TIMEOUT
)


OutputT = TypeVar("OutputT", bound=BaseModel)


class OllamaEngine:

    @staticmethod
    async def chat_message(
        model: str,
        messages: list[dict[str, Any]],
        temperature: float = 0.1,
        num_ctx: int = 4096,
        num_predict: int = 1024,
        think: bool = False,
        tools: list[dict[str, Any]] | None = None,
        response_format: dict[str, Any] | str | None = None
    ) -> dict[str, Any]:

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "think": think,
            "keep_alive": -1,
            "options": {
                "temperature": temperature,
                "num_ctx": num_ctx,
                "num_predict": num_predict
            }
        }

        if tools:
            payload["tools"] = tools

        if response_format is not None:
            payload["format"] = response_format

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
            raise ValueError("LLM output was truncated")

        message = result.get("message")

        if not isinstance(message, dict):
            raise ValueError("Invalid LLM response")

        if message.get("role") != "assistant":
            raise ValueError("Invalid LLM message role")

        content = message.get("content", "")
        tool_calls = message.get("tool_calls") or []

        if not isinstance(content, str):
            raise ValueError("Invalid LLM content")

        if not isinstance(tool_calls, list):
            raise ValueError("Invalid tool calls")

        if not content.strip() and not tool_calls:
            raise ValueError("LLM response is empty")

        return message

    @classmethod
    async def chat(
        cls,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        num_ctx: int = 4096,
        num_predict: int = 1024,
        think: bool = False,
        response_format: dict[str, Any] | str | None = None
    ) -> str:

        messages = [
            {
                "role": "system",
                "content": system_prompt.strip()
            },
            {
                "role": "user",
                "content": user_prompt.strip()
            }
        ]

        message = await cls.chat_message(
            model=model,
            messages=messages,
            temperature=temperature,
            num_ctx=num_ctx,
            num_predict=num_predict,
            think=think,
            response_format=response_format
        )

        if message.get("tool_calls"):
            raise ValueError("Unexpected tool call")

        return message["content"].strip()

    @classmethod
    async def structured(
        cls,
        model: str,
        system_prompt: str,
        user_prompt: str,
        output_schema: type[OutputT],
        temperature: float = 0.0,
        num_ctx: int = 4096,
        num_predict: int = 1024,
        think: bool = False
    ) -> OutputT:

        schema = output_schema.model_json_schema()

        system_prompt = (
            f"{system_prompt.strip()}\n\n"
            "Return a valid JSON response matching "
            "the following schema:\n"
            f"{json.dumps(schema, ensure_ascii=False)}"
        )

        result = await cls.chat(
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            num_ctx=num_ctx,
            num_predict=num_predict,
            think=think,
            response_format=schema
        )

        return output_schema.model_validate_json(result)