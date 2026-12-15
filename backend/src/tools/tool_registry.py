from collections.abc import Iterable
from typing import Any
from src.tools.base_tool import BaseTool


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, BaseTool[Any]] = {}

    def register(
        self,
        tool: BaseTool[Any]
    ) -> None:
        if not tool.name.strip():
            raise ValueError("Tool name cannot be empty")

        if tool.name in self._tools:
            raise ValueError(
                f"Tool already registered: {tool.name}"
            )

        self._tools[tool.name] = tool

    def get(
        self,
        name: str
    ) -> BaseTool[Any]:
        if name not in self._tools:
            raise KeyError(
                f"Tool not found: {name}"
            )

        return self._tools[name]

    def exists(
        self,
        name: str
    ) -> bool:
        return name in self._tools

    def list_names(self) -> list[str]:
        return list(self._tools.keys())

    def get_definitions(
        self,
        allowed_tools: Iterable[str]
    ) -> list[dict[str, Any]]:
        return [
            self.get(name).get_definition()
            for name in dict.fromkeys(allowed_tools)
        ]