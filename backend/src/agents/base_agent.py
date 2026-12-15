from typing import Any, TypeVar
from pydantic import BaseModel
from src.agents.agent_config import AgentConfig
from src.engines.llm.ollama_engine import OllamaEngine
from src.tools.base_tool import ToolContext
from src.tools.tool_registry import ToolRegistry
from src.tools.tool_executor import ToolExecutor
from src.tools.tool_loop import (
    ToolLoop,
    ToolLoopResult
)


OutputT = TypeVar("OutputT", bound=BaseModel)


class BaseAgent:

    name: str = ""
    system_prompt: str = ""
    allowed_tools: tuple[str, ...] = ()

    def __init__(
        self,
        registry: ToolRegistry,
        config: AgentConfig | None = None
    ):

        if not self.name.strip():
            raise ValueError("Agent name cannot be empty")

        if not self.system_prompt.strip():
            raise ValueError("Agent system prompt cannot be empty")

        self.config = config or AgentConfig()
        self.registry = registry
        self.executor = ToolExecutor(
            registry=self.registry,
            allowed_tools=self.allowed_tools,
            timeout=self.config.tool_timeout
        )
        self.tool_loop = ToolLoop(
            executor=self.executor,
            max_iterations=self.config.max_iterations,
            max_tool_calls=self.config.max_tool_calls,
            max_tool_result_chars=(
                self.config.max_tool_result_chars
            )
        )

    @staticmethod
    def validate_prompt(prompt: str) -> str:
        if not prompt.strip():
            raise ValueError("Agent prompt cannot be empty")

        return prompt.strip()

    async def run(
        self,
        user_prompt: str,
        context: ToolContext
    ) -> ToolLoopResult:
        user_prompt = self.validate_prompt(
            user_prompt
        )

        if self.allowed_tools:
            return await self.tool_loop.run(
                model=self.config.model,
                system_prompt=self.system_prompt,
                user_prompt=user_prompt,
                context=context,
                temperature=self.config.temperature,
                num_ctx=self.config.num_ctx,
                num_predict=self.config.num_predict,
                think=self.config.think
            )

        content = await OllamaEngine.chat(
            model=self.config.model,
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            temperature=self.config.temperature,
            num_ctx=self.config.num_ctx,
            num_predict=self.config.num_predict,
            think=self.config.think
        )

        return ToolLoopResult(
            content=content,
            tool_calls=[],
            iterations=1
        )

    async def run_structured(
        self,
        user_prompt: str,
        output_schema: type[OutputT]
    ) -> OutputT:
        user_prompt = self.validate_prompt(
            user_prompt
        )
        return await OllamaEngine.structured(
            model=self.config.model,
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            output_schema=output_schema,
            temperature=self.config.temperature,
            num_ctx=self.config.num_ctx,
            num_predict=self.config.num_predict,
            think=self.config.think
        )

    async def execute_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        context: ToolContext
    ) -> dict[str, Any]:

        return await self.executor.execute(
            name=name,
            arguments=arguments,
            context=context
        )

    def get_info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "model": self.config.model,
            "allowed_tools": list(self.allowed_tools),
            "temperature": self.config.temperature,
            "num_ctx": self.config.num_ctx,
            "num_predict": self.config.num_predict,
            "max_iterations": self.config.max_iterations
        }