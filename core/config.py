"""
Central configuration. Every setting comes from the .env file (see .env.example).
Nothing secret is ever hard-coded in the source.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


# ---------- AI provider ----------
# LLM_PROVIDER picks which API scores resumes and writes questions: "claude" or "deepseek".
LLM_PROVIDER = _get("LLM_PROVIDER", "claude").lower()
if LLM_PROVIDER not in ("claude", "deepseek"):
    raise ValueError(f"LLM_PROVIDER must be 'claude' or 'deepseek', got {LLM_PROVIDER!r}")

# Claude (Anthropic)
ANTHROPIC_API_KEY = _get("ANTHROPIC_API_KEY")
CLAUDE_MODEL = _get("CLAUDE_MODEL", "claude-sonnet-5-5")

# DeepSeek
DEEPSEEK_API_KEY = _get("DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = _get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = _get("DEEPSEEK_MODEL", "deepseek-flash")

LLM_MODEL = CLAUDE_MODEL if LLM_PROVIDER == "claude" else DEEPSEEK_MODEL
LLM_KEY_NAME = "ANTHROPIC_API_KEY" if LLM_PROVIDER == "claude" else "DEEPSEEK_API_KEY"
# If the chosen provider has no key, the app runs in OFFLINE mode (simple keyword
# scoring, template questions) so you can develop without spending API credits.
OFFLINE_MODE = not (ANTHROPIC_API_KEY if LLM_PROVIDER == "claude" else DEEPSEEK_API_KEY)

# ---------- Database ----------
# "sqlite" (default): one local file, no server/password. "mysql": uses DB_* below.
DB_BACKEND = _get("DB_BACKEND", "sqlite").lower()
if DB_BACKEND not in ("sqlite", "mysql"):
    raise ValueError(f"DB_BACKEND must be 'sqlite' or 'mysql', got {DB_BACKEND!r}")
SQLITE_PATH = BASE_DIR / _get("SQLITE_PATH", "data/hiring.db")

# MySQL (only used when DB_BACKEND=mysql)
DB_HOST = _get("DB_HOST", "localhost")
DB_PORT = int(_get("DB_PORT", "3306"))
DB_USER = _get("DB_USER", "hiring_user")
DB_PASSWORD = _get("DB_PASSWORD", "")
DB_NAME = _get("DB_NAME", "ai_hiring")

# ---------- SMTP (email) ----------
SMTP_HOST = _get("SMTP_HOST")
SMTP_PORT = int(_get("SMTP_PORT", "587"))
SMTP_USER = _get("SMTP_USER")
SMTP_PASSWORD = _get("SMTP_PASSWORD")
SMTP_FROM = _get("SMTP_FROM") or SMTP_USER
# If SMTP is not configured, emails are written to data/outbox/ as .eml files
# instead of being sent. Open them with any mail client to check them.
EMAIL_DRY_RUN = not (SMTP_HOST and SMTP_USER and SMTP_PASSWORD)

# ---------- Company / hiring settings ----------
COMPANY_NAME = _get("COMPANY_NAME", "Your Company Pvt Ltd")
COMPANY_ADDRESS = _get("COMPANY_ADDRESS", "Address line, City, State")
HR_NAME = _get("HR_NAME", "HR Manager")
TIMEZONE = _get("TIMEZONE", "Asia/Kolkata")
DEFAULT_TOP_N = int(_get("DEFAULT_TOP_N", "3"))
MAX_RESUME_CHARS = int(_get("MAX_RESUME_CHARS", "12000"))
# How many resumes are extracted + scored at the same time (big batches, e.g. 100 files).
# Lower it if the AI provider returns rate-limit errors.
SCORING_WORKERS = max(1, int(_get("SCORING_WORKERS", "8")))

# ---------- LangGraph ----------
# Where each candidate's hiring workflow (paused at HR steps) is saved between runs.
CHECKPOINT_PATH = BASE_DIR / _get("CHECKPOINT_PATH", "data/workflows.db")

# ---------- Folders ----------
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
OFFER_DIR = DATA_DIR / "offer_letters"
OUTBOX_DIR = DATA_DIR / "outbox"
for _d in (UPLOAD_DIR, OFFER_DIR, OUTBOX_DIR):
    _d.mkdir(parents=True, exist_ok=True)
