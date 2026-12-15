from dataclasses import dataclass


@dataclass(frozen=True)
class AgentConfig:
    model: str = "qwen3:8b"
    temperature: float = 0.1
    num_ctx: int = 4096
    num_predict: int = 1024
    think: bool = False
    max_iterations: int = 5
    max_tool_calls: int = 8
    tool_timeout: float = 30.0
    max_tool_result_chars: int = 6000

    def __post_init__(self):
        if not self.model.strip():
            raise ValueError("Model name cannot be empty")
        if not 0 <= self.temperature <= 2:
            raise ValueError("Invalid temperature")

        if self.num_ctx <= 0:
            raise ValueError("Invalid context size")

        if not 0 < self.num_predict < self.num_ctx:
            raise ValueError("Invalid output token limit")

        if self.max_iterations < 1:
            raise ValueError("Invalid iteration limit")

        if self.max_tool_calls < 1:
            raise ValueError("Invalid tool call limit")

        if self.tool_timeout <= 0:
            raise ValueError("Invalid tool timeout")

        if self.max_tool_result_chars < 256:
            raise ValueError("Tool result limit is too small")