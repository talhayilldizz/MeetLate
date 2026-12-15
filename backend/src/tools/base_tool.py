from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Generic, TypeVar
from pydantic import BaseModel, ConfigDict


class ToolArguments(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )


InputT = TypeVar("InputT", bound=ToolArguments)


@dataclass(frozen=True)
class ToolContext:
    session_id: int | None = None
    workflow_id: str | None = None


class BaseTool(ABC, Generic[InputT]):
    name: str
    description: str
    input_schema: type[InputT]

    def get_definition(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.input_schema.model_json_schema()
            }
        }

    async def invoke(
        self,
        arguments: dict[str, Any],
        context: ToolContext
    ) -> Any:

        validated_arguments = self.input_schema.model_validate(
            arguments
        )

        return await self.run(
            validated_arguments,
            context
        )

    @abstractmethod
    async def run(
        self,
        arguments: InputT,
        context: ToolContext
    ) -> Any:

        raise NotImplementedError