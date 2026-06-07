import os
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
MOCK_DATA_DIR = BACKEND_DIR / "mock_data"
EXTREME_MOCK_DATA_DIR = BACKEND_DIR / "mock_data_extreme"
STATE_STORE_DIR = BACKEND_DIR / ".runtime"
STATE_STORE_PATH = STATE_STORE_DIR / "state_store.json"
STATE_STORE_SQLITE_PATH = STATE_STORE_DIR / "state_store.sqlite3"

APP_NAME = "Meituan AI Hackathon Day 4 API"
APP_VERSION = "0.4.0"
SESSION_COOKIE_NAME = "maituan_ai_session"
SESSION_COOKIE_MAX_AGE = 60 * 60 * 8
DEFAULT_FRONTEND_ORIGINS = [
    "http://127.0.0.1:3000",
    "http://localhost:3000",
    "http://127.0.0.1:3001",
    "http://localhost:3001",
    "http://127.0.0.1:3102",
    "http://localhost:3102",
]
FRONTEND_ORIGINS = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", ",".join(DEFAULT_FRONTEND_ORIGINS)).split(",")
    if origin.strip()
]
FRONTEND_ORIGIN_REGEX = os.getenv(
    "FRONTEND_ORIGIN_REGEX",
    r"https?://(localhost|127\.0\.0\.1|0\.0\.0\.0|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+|192\.168\.\d+\.\d+):\d+",
)


def _load_local_env_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


for env_file in (REPO_ROOT / ".env", BACKEND_DIR / ".env"):
    _load_local_env_file(env_file)

LLM_PROVIDER = "qwen"
LLM_API_KEY_ENV_NAMES = ("QWEN_API_KEY", "DASHSCOPE_API_KEY")
LLM_MODEL = os.getenv("QWEN_MODEL", "qwen-plus")
LLM_CHAT_COMPLETIONS_URL = os.getenv(
    "QWEN_CHAT_COMPLETIONS_URL",
    "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
)
LLM_TIMEOUT_SECONDS = float(os.getenv("QWEN_TIMEOUT_SECONDS", "20"))
LLM_ROUTE_ENABLED = os.getenv("QWEN_ROUTE_ENABLED", "true").lower() != "false"
LLM_EXTRACTION_ENABLED = os.getenv("QWEN_EXTRACTION_ENABLED", "true").lower() != "false"
LLM_EXPLANATION_ENABLED = os.getenv("QWEN_EXPLANATION_ENABLED", "true").lower() != "false"


def resolve_llm_api_key() -> str | None:
    for env_name in LLM_API_KEY_ENV_NAMES:
        value = os.getenv(env_name)
        if value:
            return value
    return None
