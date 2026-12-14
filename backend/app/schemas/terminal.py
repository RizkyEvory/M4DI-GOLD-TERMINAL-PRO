"""Validated Pydantic schemas for backend API endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ManualEventIn(BaseModel):
    event_name: str = Field(min_length=2, max_length=200)
    currency: str = Field(default="USD", min_length=2, max_length=16)
    country: str = Field(default="United States", max_length=64)
    scheduled_utc: str = Field(description="ISO-8601 UTC timestamp, e.g. 2026-12-16T19:00:00Z")
    impact_level: Literal["HIGH", "MEDIUM", "LOW"] = "MEDIUM"
    actual: str | None = None
    forecast: str | None = None
    previous: str | None = None
    revision: str | None = None
    source: str = Field(default="manual_entry", max_length=64)


class CsvImportIn(BaseModel):
    csv_text: str = Field(min_length=10, max_length=2_000_000)


class CandleCsvImportIn(BaseModel):
    symbol: Literal["XAUUSD", "GC", "GLD", "DXY", "US10Y", "US10Y_REAL"]
    timeframe: Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"] = "D1"
    csv_text: str = Field(min_length=10, max_length=2_000_000)
    source_label: str = Field(default="csv_manual", max_length=64)


class BacktestRequest(BaseModel):
    symbol: Literal["XAUUSD", "GC", "GLD", "DXY"] = "GC"
    timeframe: Literal["M15", "M30", "H1", "H4", "D1", "W1"] = "D1"
    strategy_name: str = Field(default="EMA Cross + ATR Risk Model", max_length=120)
    fast_ema: int = Field(default=20, ge=3, le=100)
    slow_ema: int = Field(default=50, ge=10, le=250)
    atr_sl_mult: float = Field(default=1.5, ge=0.5, le=5.0)
    tp_rr: float = Field(default=2.0, ge=0.8, le=8.0)
    spread: float = Field(default=0.30, ge=0.0, le=20.0)
    slippage: float = Field(default=0.10, ge=0.0, le=10.0)
    commission_per_trade: float = Field(default=0.0, ge=0.0, le=100.0)
    train_ratio: float = Field(default=0.70, ge=0.40, le=0.90)
    walk_forward_folds: int = Field(default=3, ge=2, le=8)


class AiChatRequest(BaseModel):
    session_id: int | None = None
    provider_id: Literal["deepseek", "openai", "anthropic", "openrouter"] = "deepseek"
    model: str | None = Field(default=None, max_length=80)
    template: Literal[
        "custom",
        "macro_summary",
        "bull_vs_bear",
        "technical_quant_explain",
        "scenario_analysis",
        "news_digest",
    ] = "custom"
    prompt: str = Field(default="", max_length=4000)
    symbol: str = Field(default="GC", max_length=16)
    timeframe: str = Field(default="D1", max_length=16)


class SettingsUpdateIn(BaseModel):
    display_timezone: str | None = Field(default=None, max_length=64)
    refresh_interval_sec: int | None = Field(default=None, ge=15, le=3600)
    min_signal_confidence: float | None = Field(default=None, ge=0.1, le=0.95)
    alpha_vantage_api_key: str | None = Field(default=None, max_length=128)
    metals_dev_api_key: str | None = Field(default=None, max_length=128)
    fred_api_key: str | None = Field(default=None, max_length=128)
    deepseek_api_key: str | None = Field(default=None, max_length=256)
    openai_api_key: str | None = Field(default=None, max_length=256)
    anthropic_api_key: str | None = Field(default=None, max_length=256)
    openrouter_api_key: str | None = Field(default=None, max_length=256)
    mt5_enabled: bool | None = None
    mt5_xauusd_symbol: str | None = Field(default=None, max_length=32)
    mt5_dxy_symbol: str | None = Field(default=None, max_length=32)
    mt5_gc_symbol: str | None = Field(default=None, max_length=32)
