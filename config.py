"""Central configuration for HeritageVault.

All environment-dependent values live here so the rest of the application never
reads ``os.environ`` directly. Secrets are loaded from the environment or from a
local ``.env`` file that is excluded from version control.
"""

from __future__ import annotations

import os
from pathlib import Path

try:  # python-dotenv is optional at import time so diagnostics still work.
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - only hit in a broken install
    load_dotenv = None


BASE_DIR = Path(__file__).resolve().parent
_ENV_FILE = BASE_DIR / ".env"

if load_dotenv is not None and _ENV_FILE.exists():
    load_dotenv(_ENV_FILE)


def _env_path(name: str, default: Path) -> Path:
    """Return a path from the environment, falling back to ``default``."""
    raw = os.getenv(name, "").strip()
    return Path(raw).expanduser() if raw else default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(float(os.getenv(name, str(default))))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# Application identity
# ---------------------------------------------------------------------------
APP_NAME = "HeritageVault"
APP_SUBTITLE = "AI-Powered Heritage Preservation & Museum Intelligence Platform"
APP_VERSION = "0.1.0"

# ---------------------------------------------------------------------------
# Filesystem paths
# ---------------------------------------------------------------------------
DATA_DIR = _env_path("HERITAGEVAULT_DATA_DIR", BASE_DIR / "data")
DATABASE_PATH = _env_path("HERITAGEVAULT_DB_PATH", DATA_DIR / "heritagevault.db")
UPLOAD_DIR = _env_path("HERITAGEVAULT_UPLOAD_DIR", DATA_DIR / "uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Gemini / AI assistant configuration
# ---------------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
GEMINI_TEMPERATURE = min(max(_env_float("GEMINI_TEMPERATURE", 0.2), 0.0), 2.0)
GEMINI_MAX_OUTPUT_TOKENS = max(_env_int("GEMINI_MAX_OUTPUT_TOKENS", 1200), 128)
AI_CONTEXT_ROW_LIMIT = min(max(_env_int("AI_CONTEXT_ROW_LIMIT", 40), 5), 200)

# Controls whether live Gemini requests are permitted.
# Default is False; set ENABLE_LIVE_GEMINI=true in the environment to enable.
ENABLE_LIVE_GEMINI = os.getenv("ENABLE_LIVE_GEMINI", "").strip().lower() in ("1", "true", "yes")

# Values that indicate a placeholder rather than a real key.
_PLACEHOLDER_KEYS = {"", "your-key-here", "your_api_key", "changeme", "none"}

# ---------------------------------------------------------------------------
# Planned product modules (used by the navigation shell and roadmap)
# ---------------------------------------------------------------------------
PLANNED_MODULES: tuple[dict[str, str], ...] = (
    {
        "key": "dashboard",
        "name": "Dashboard",
        "summary": "Collection health, conservation load and visitor performance at a glance.",
    },
    {
        "key": "catalog",
        "name": "Smart Artifact Catalog",
        "summary": "Searchable, filterable catalogue with rich artifact records and imagery.",
    },
    {
        "key": "heritage_guard",
        "name": "HeritageGuard",
        "summary": "Explainable risk scoring for every artifact, with transparent reasons.",
    },
    {
        "key": "conservation",
        "name": "Conservation Management",
        "summary": "Plan, schedule and track conservation treatments and costs.",
    },
    {
        "key": "exhibitions",
        "name": "Exhibition Intelligence",
        "summary": "Readiness checks and conflict detection before artifacts go on display.",
    },
    {
        "key": "visitors",
        "name": "Visitor Intelligence",
        "summary": "Attendance, revenue and satisfaction trends across galleries.",
    },
    {
        "key": "restoration",
        "name": "Restoration Timeline",
        "summary": "Chronological restoration history with follow-up requirements.",
    },
    {
        "key": "assistant",
        "name": "AI Heritage Assistant",
        "summary": "Gemini-powered answers grounded strictly in the museum database.",
    },
)

MODULE_KEYS: tuple[str, ...] = tuple(module["key"] for module in PLANNED_MODULES)


def get_module_meta(key: str) -> dict[str, str] | None:
    """Return the module metadata dict for ``key``, or ``None`` if unknown."""
    for module in PLANNED_MODULES:
        if module["key"] == key:
            return module
    return None


def ensure_directories() -> None:
    """Create the runtime directories the application needs."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def gemini_is_configured() -> bool:
    """Return ``True`` when a plausible Gemini API key is present."""
    key = GEMINI_API_KEY.strip().lower()
    return bool(key) and key not in _PLACEHOLDER_KEYS and len(key) >= 20


def masked_database_path() -> str:
    """Display-friendly database path for the UI."""
    try:
        return str(DATABASE_PATH)
    except Exception:  # pragma: no cover - defensive only
        return "<unavailable>"
