import os
from pathlib import Path
from sqlalchemy import URL

APP_NAME = os.getenv("APP_NAME","LocalSpeak")

DATA_DIR = Path(
    os.getenv("DATA_DIR", "./data")
)

DATABASE_PATH = Path(
    os.getenv(
        "DATABASE_PATH",
        str(DATA_DIR / "database" / "localspeak.db")
    )
)

REPORTS_DIR = Path(
    os.getenv(
        "REPORTS_DIR",
        str(DATA_DIR / "meetings")
    )
)

WEIGHTS_DIR = Path(
    os.getenv(
        "WEIGHTS_DIR",
        str(DATA_DIR / "weights")
    )
)

DATABASE_URL = URL.create(
    drivername="sqlite+aiosqlite",
    database=str(DATABASE_PATH)
)

def create_directories():
    DATABASE_PATH.parent.mkdir(
        parents=True, exist_ok=True
    )

    REPORTS_DIR.mkdir(
        parents=True, exist_ok=True
    )

    WEIGHTS_DIR.mkdir(
        parents=True, exist_ok=True
    )

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://127.0.0.1:11434"
)
OLLAMA_TIMEOUT = float(
    os.getenv("OLLAMA_TIMEOUT", "120")
)


STT_DEVICE = os.getenv("STT_DEVICE", "cpu")
STT_COMPUTE_TYPE = os.getenv(
    "STT_COMPUTE_TYPE",
    "int8"
)
STT_CPU_THREADS = int(
    os.getenv("STT_CPU_THREADS", "4")
)
STT_MODEL_DIR = WEIGHTS_DIR / "whisper"

TTS_DEVICE = os.getenv("TTS_DEVICE", "cpu")
TTS_MODELS_DIR = WEIGHTS_DIR / "tts"


DEFAULT_TRANSLATION_MODEL = "translategemma:4b"