import csv
import platform
import shutil
import subprocess
from pathlib import Path
import psutil
from src.schemas.model_schema import (
    GPUInfo,
    HardwareInfo
)


class HardwareDetector:
    @staticmethod
    def get_memory_limit() -> int | None:
        path = Path("/sys/fs/cgroup/memory.max")
        try:
            value = path.read_text().strip()
            if value == "max":
                return None

            limit = int(value)
            return limit if limit > 0 else None

        except (OSError, ValueError):
            return None

    @staticmethod
    def get_gpus() -> tuple[list[GPUInfo], str | None]:
        executable = shutil.which("nvidia-smi")
        if executable is None:
            return [], "nvidia-smi is not available"

        try:
            result = subprocess.run(
                [
                    executable,
                    "--query-gpu=name,memory.total,memory.free,driver_version",
                    "--format=csv,noheader,nounits"
                ],
                capture_output=True,
                text=True,
                timeout=5,
                check=True
            )

            gpus = []

            for row in csv.reader(
                result.stdout.splitlines()
            ):
                if len(row) != 4:
                    continue

                name, total, free, driver = [
                    value.strip()
                    for value in row
                ]

                gpus.append(
                    GPUInfo(
                        name=name,
                        vram_total_mib=int(total),
                        vram_free_mib=int(free),
                        driver_version=driver
                    )
                )

            if not gpus:
                return [], "No GPU information returned"

            return gpus, None

        except (
            OSError,
            subprocess.SubprocessError,
            ValueError
        ):
            return [], "GPU information could not be retrieved"

    @classmethod
    def detect(cls) -> HardwareInfo:
        memory = psutil.virtual_memory()
        gpus, gpu_message = cls.get_gpus()
        return HardwareInfo(
            os=platform.system(),
            architecture=platform.machine(),
            cpu_logical_cores=psutil.cpu_count(
                logical=True
            ),
            cpu_physical_cores=psutil.cpu_count(
                logical=False
            ),
            ram_total_bytes=memory.total,
            ram_available_bytes=memory.available,
            cgroup_memory_limit_bytes=(
                cls.get_memory_limit()
            ),
            gpu_status=(
                "available" if gpus else "unknown"
            ),
            gpus=gpus,
            gpu_message=gpu_message
        )