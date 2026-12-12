import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CHINOOK_DB_PATH = DATA_DIR / "chinook.db"
SESSIONS_DB_PATH = DATA_DIR / "sessions.db"
WORKSPACE_DIR = BASE_DIR / "workspace"

SQL_MAX_ROWS = 100
SQL_TIMEOUT_SECONDS = 5.0
CHART_TIMEOUT_SECONDS = 10.0

# Supports Gemini directly ("gemini-2.5-flash") OR Grok/Groq via LiteLLM
# e.g. "xai/grok-3-mini" (needs XAI_API_KEY) or "groq/llama-3.3-70b-versatile" (needs GROQ_API_KEY)
DEFAULT_MODEL = os.getenv("DEFAULT_LLM_MODEL", "xai/grok-3-mini")