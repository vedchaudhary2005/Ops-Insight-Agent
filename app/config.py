from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CHINOOK_DB_PATH = DATA_DIR / "chinook.db"
SESSIONS_DB_PATH = DATA_DIR / "sessions.db"
WORKSPACE_DIR = BASE_DIR / "workspace"

SQL_MAX_ROWS = 100
SQL_TIMEOUT_SECONDS = 5.0
CHART_TIMEOUT_SECONDS = 10.0
DEFAULT_MODEL = "gemini-2.5-flash"