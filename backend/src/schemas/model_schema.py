from typing import Literal
from pydantic import BaseModel, ConfigDict


class ModelCatalogItem(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    name: str
    category: Literal[
        "stt",
        "translation",
        "tts",
        "agent"
    ]
    provider: Literal[
        "ollama",
        "faster-whisper",
        "piper"
    ]
    model_name: str
    description: str
    selectable: bool = False
    required: bool = False
    language: str | None = None

class ModelInventoryItem(ModelCatalogItem):
    status: Literal[
        "installed",
        "missing",
        "incomplete",
        "unknown"
    ]

    size_bytes: int | None = None
    selected: bool = False


class GPUInfo(BaseModel):
    name: str
    vram_total_mib: int
    vram_free_mib: int
    driver_version: str


class HardwareInfo(BaseModel):
    scope: str = "backend_environment"
    os: str
    architecture: str
    cpu_logical_cores: int | None
    cpu_physical_cores: int | None
    ram_total_bytes: int
    ram_available_bytes: int
    cgroup_memory_limit_bytes: int | None = None
    gpu_status: Literal[
        "available",
        "unknown"
    ]
    gpus: list[GPUInfo]
    gpu_message: str | None = None

class ModelDownloadRequest(BaseModel):
    model_id: str


class ModelDownloadResponse(BaseModel):
    id: str
    model_id: str
    model_name: str
    provider: Literal[
        "ollama",
        "faster-whisper",
        "piper"
    ]
    status: Literal[
        "pending",
        "downloading",
        "cancelling",
        "cancelled",
        "completed",
        "failed",
        "interrupted"
    ]
    message: str
    progress: float | None = None
    downloaded_bytes: int | None = None
    total_bytes: int | None = None
    started_at: str
    completed_at: str | None = None
    error: str | None = None
    history_error: str | None = None

class ModelDeleteResponse(BaseModel):
    model_id: str
    status: Literal["missing"]
    message: str