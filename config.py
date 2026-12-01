"""
config.py — Q-AIRA Central Configuration
=========================================
Loads all environment variables via pydantic-settings.
Provides typed, validated configuration to the rest of the application.

Security:
- Secrets are loaded from environment variables only.
- No default values are provided for GOOGLE_API_KEY.
- Configuration is read-only after initialisation.
"""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_PROJECT_ROOT = Path(__file__).resolve().parent
_ENV_FILE = _PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Application-wide settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Gemini ────────────────────────────────────────────────────────────────
    google_api_key: str = Field(
        ...,  # Required — no default
        repr=False,
        description="Google Gemini API key. Must be set in .env.",
    )
    gemini_model: str = Field(
        default="gemini-3.5-flash-lite",
        description="Gemini model identifier.",
    )
    gemini_temperature: float = Field(
        default=0.3,
        ge=0.0,
        le=1.0,
        description="Sampling temperature for Gemini.",
    )
    gemini_max_output_tokens: int = Field(
        default=4096,
        ge=256,
        le=8192,
        description="Maximum output tokens per Gemini call.",
    )
    gemini_timeout_seconds: float = Field(
        default=30.0,
        ge=5.0,
        le=120.0,
        description="Timeout in seconds for Gemini API requests.",
    )

    # ── Database ──────────────────────────────────────────────────────────────
    db_path: str = Field(
        default="database/qaira.db",
        description="Path to the SQLite database file (relative to project root if not absolute).",
    )

    # ── Application ───────────────────────────────────────────────────────────
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        description="Python logging level.",
    )
    rate_limit_rpm: int = Field(
        default=60,
        ge=1,
        le=600,
        description="Maximum Gemini API requests per minute.",
    )
    session_secret: str = Field(
        default="change_this_in_production",
        repr=False,
        description="Secret key for session management.",
    )

    # ── Derived helpers ───────────────────────────────────────────────────────
    @property
    def db_path_resolved(self) -> Path:
        """Return the absolute path to the SQLite database."""
        path = Path(self.db_path)
        if path.is_absolute():
            return path
        return (_PROJECT_ROOT / path).resolve()

    @field_validator("google_api_key")
    @classmethod
    def _api_key_must_not_be_placeholder(cls, v: str) -> str:
        if v.strip() in ("", "your_google_api_key_here"):
            raise ValueError(
                "GOOGLE_API_KEY is not set. "
                "Copy .env.example to .env and add your real API key."
            )
        return v.strip()


class ConfigurationError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the singleton Settings instance (cached after first call).

    Raises ConfigurationError with actionable instructions when the
    .env file is missing or GOOGLE_API_KEY is not set.
    """
    try:
        return Settings()
    except Exception as exc:
        env_exists = _ENV_FILE.exists()
        if not env_exists:
            hint = (
                "Configuration error: .env file not found.\n\n"
                f"Expected location: {_ENV_FILE}\n\n"
                "To fix:\n"
                "  1. Copy .env.example to .env:\n"
                f'       copy "{_PROJECT_ROOT / ".env.example"}" "{_ENV_FILE}"\n'
                "  2. Open .env and replace 'your_google_api_key_here' with your real API key.\n"
                "  3. Get a free API key at https://aistudio.google.com/apikey\n"
            )
        else:
            hint = (
                "Configuration error: GOOGLE_API_KEY is missing or invalid.\n\n"
                f"Your .env file exists at: {_ENV_FILE}\n\n"
                "To fix:\n"
                "  1. Open .env and set GOOGLE_API_KEY to your real API key.\n"
                "  2. Remove quotes around the value.\n"
                "  3. Get a free API key at https://aistudio.google.com/apikey\n"
            )
        raise ConfigurationError(hint) from exc


def configure_logging() -> None:
    """Configure root logger based on settings.

    If settings cannot be loaded (missing API key), falls back to INFO level
    so that the error message is still visible.
    """
    try:
        settings = get_settings()
        level = getattr(logging, settings.log_level)
    except ConfigurationError:
        level = logging.INFO
        raise  # Re-raise after setting up basic logging
    finally:
        logging.basicConfig(
            level=level,
            format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )


# ── Module-level constants (not secrets) ──────────────────────────────────────
APP_TITLE = "Q-AIRA — Intelligent Automation Governance Platform"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = (
    "Quantum-Aware Intelligent Risk Analyzer: "
    "Multi-agent AI governance for e-commerce, medical, and quantum analysis."
)

CRITICALITY_LEVELS = ["Low", "Medium", "High"]
AUTOMATION_DECISIONS = ["Fully Automated", "Human Review Required", "Human Approval Mandatory"]
MEDICAL_DECISIONS = [
    "Educational Purpose Only",
    "Doctor Consultation Recommended",
    "Immediate Hospital Visit Recommended",
]
SUPPORTED_LANGUAGES = ["English", "Telugu", "Hindi", "Tamil", "Auto-Detect"]
