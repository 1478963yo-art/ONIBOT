import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent

MODEL = os.environ.get("OMNI_MODEL", "qwen3:14b")
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1")
SANDBOX_MODE = os.environ.get("OMNI_SANDBOX", "bashkit").lower()
GOOGLE_CREDENTIALS_FILE = os.environ.get("GOOGLE_CREDENTIALS_FILE", "credentials.json")
GOOGLE_TOKEN_FILE = os.environ.get("GOOGLE_TOKEN_FILE", "token.json")
DB_FILE = PROJECT_ROOT / os.environ.get("OMNI_DB_FILE", "data/history.db")
DOWNLOADS_DIR = PROJECT_ROOT / "data" / "downloads"

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]
