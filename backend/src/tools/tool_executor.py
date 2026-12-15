import asyncio
import json
import logging
from collections.abc import Iterable
from typing import Any
from pydantic import ValidationError
from src.tools.base_tool import ToolContext
from src.tools.tool_registry import ToolRegistry
logger = logging.getLogger(__name__)

class ToolExecutor:
    def __init__(
        self,
        registry: ToolRegistry,
        allowed_tools: Iterable[str],
        timeout: float = 30.0
    ):
        if timeout <= 0:
            raise ValueError("Timeout must be positive")

        self.registry = registry
        self.allowed_tools = frozenset(allowed_tools)
        self.timeout = timeout

        for name in self.allowed_tools:
            self.registry.get(name)

    def get_definitions(self) -> list[dict[str, Any]]:
        return self.registry.get_definitions(
            sorted(self.allowed_tools)
        )

    async def execute(
        self,
        name: str,
        arguments: dict[str, Any],
        context: ToolContext
    ) -> dict[str, Any]:
        if not self.registry.exists(name):
            return {
                "success": False,
                "tool": name,
                "error": "Tool not found",
                "error_code": "TOOL_NOT_FOUND"
            }

        if name not in self.allowed_tools:
            return {
                "success": False,
                "tool": name,
                "error": "Tool access denied",
                "error_code": "ACCESS_DENIED"
            }

        tool = self.registry.get(name)
        try:
            result = await asyncio.wait_for(
                tool.invoke(
                    arguments=arguments,
                    context=context
                ),
                timeout=self.timeout
            )

            serialized_result = json.loads(
                json.dumps(
                    result,
                    ensure_ascii=False,
                    allow_nan=False
                )
            )

            return {
                "success": True,
                "tool": name,
                "data": serialized_result
            }

        except ValidationError as error:
            details = [
                {
                    "field": list(item["loc"]),
                    "type": item["type"]
                }
                for item in error.errors()
            ]
            return {
                "success": False,
                "tool": name,
                "error": "Invalid tool arguments",
                "error_code": "VALIDATION_ERROR",
                "details": details
            }

        except TimeoutError:
            return {
                "success": False,
                "tool": name,
                "error": "Tool execution timed out",
                "error_code": "TIMEOUT"
            }

        except Exception as error:
            logger.error(
                "Tool %s failed: %s",
                name,
                type(error).__name__
            )
            return {
                "success": False,
                "tool": name,
                "error": "Tool execution failed",
                "error_code": "EXECUTION_ERROR"
            }