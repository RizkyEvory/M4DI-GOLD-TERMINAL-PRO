"""Centralized backend configuration loaded from environment variables and local .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DB_DIR = DATA_DIR / "database"
CACHE_DIR = DATA_DIR / "cache"
EXPORTS_DIR = DATA_DIR / "exports"
BACKUPS_DIR = DATA_DIR / "backups"
LOGS_DIR = PROJECT_ROOT / "logs"
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"


def mask_secret(value: str | None) -> str:
    """Return a masked representation of an API key, never exposing full secrets."""
    if not value:
        return ""
    v = value.strip()
    if len(v) <= 6:
        return "***"
    return f"{v[:3]}***{v[-3:]}"


class Settings(BaseSettings):
    """Application settings strictly bound to backend runtime."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="M4DI~UciH4 GOLD TERMINAL PRO")
    app_version: str = Field(default="1.0.0")
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1024, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(default="INFO")

    database_url: str = Field(
        default=f"sqlite:///{(DB_DIR / 'm4di_gold_terminal.db').as_posix()}"
    )

    # Free / optional market & macro providers (backend-only)
    alpha_vantage_api_key: str = Field(default="")
    fred_api_key: str = Field(default="")
    metals_dev_api_key: str = Field(default="")

    # Optional local MetaTrader 5 bridge
    mt5_enabled: bool = Field(default=False)
    mt5_xauusd_symbol: str = Field(default="XAUUSD")
    mt5_dxy_symbol: str = Field(default="DXY")
    mt5_gc_symbol: str = Field(default="GOLD")
    mt5_server_utc_offset_hours: int | None = Field(default=None, ge=-12, le=14)

    # Optional AI providers (terminal operates fully without keys)
    deepseek_api_key: str = Field(default="")
    deepseek_model: str = Field(default="deepseek-chat")
    openai_api_key: str = Field(default="")
    openai_model: str = Field(default="gpt-4o-mini")
    anthropic_api_key: str = Field(default="")
    anthropic_model: str = Field(default="claude-3-5-sonnet-20241022")
    openrouter_api_key: str = Field(default="")
    openrouter_model: str = Field(default="openrouter/free")

    # Data Quality & Cache
    quote_live_max_age_sec: int = Field(default=120, ge=10)
    quote_delayed_max_age_sec: int = Field(default=900, ge=60)
    cache_ttl_sec: int = Field(default=60, ge=5)
    display_timezone: str = Field(default="Asia/Jakarta")
    data_retention_days: int = Field(default=365, ge=7)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance and ensure local folders exist."""
    for folder in (DB_DIR, CACHE_DIR, EXPORTS_DIR, BACKUPS_DIR, LOGS_DIR):
        folder.mkdir(parents=True, exist_ok=True)
    return Settings()
