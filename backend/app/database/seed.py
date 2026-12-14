"""Idempotent registry seeding (symbols, providers, default settings). NEVER seeds fake prices or news."""

from __future__ import annotations

import json
from sqlalchemy.orm import Session

from backend.app.database.models import AppSetting, MarketSymbol, ProviderRegistry, ProviderStatus


DEFAULT_SYMBOLS = [
    {
        "symbol": "XAUUSD",
        "display_name": "Gold Spot / US Dollar",
        "instrument_type": "SPOT",
        "currency": "USD",
        "exchange": "OTC SPOT",
        "description": "Spot Gold priced in USD per troy ounce. Never substituted with Futures.",
    },
    {
        "symbol": "GC",
        "display_name": "COMEX Gold Futures",
        "instrument_type": "FUTURES",
        "currency": "USD",
        "exchange": "COMEX",
        "description": "COMEX Gold Futures contract. Explicitly distinct from XAUUSD Spot.",
    },
    {
        "symbol": "GLD",
        "display_name": "SPDR Gold Shares ETF",
        "instrument_type": "ETF",
        "currency": "USD",
        "exchange": "NYSE Arca",
        "description": "Gold-backed ETF benchmark.",
    },
    {
        "symbol": "DXY",
        "display_name": "US Dollar Index",
        "instrument_type": "INDEX",
        "currency": "USD",
        "exchange": "ICE / FRED Proxy",
        "description": "US Dollar Index. Proxy datasets are explicitly labeled if official ICE feed is unavailable.",
    },
    {
        "symbol": "US10Y",
        "display_name": "US 10-Year Nominal Treasury Yield",
        "instrument_type": "YIELD",
        "currency": "USD",
        "exchange": "US Treasury / FRED",
        "description": "FRED DGS10 nominal 10Y Treasury constant maturity yield.",
    },
    {
        "symbol": "US10Y_REAL",
        "display_name": "US 10-Year TIPS Real Yield",
        "instrument_type": "YIELD",
        "currency": "USD",
        "exchange": "US Treasury / FRED",
        "description": "FRED DFII10 10Y inflation-indexed real yield.",
    },
]


DEFAULT_PROVIDERS = [
    {
        "provider_id": "alpha_vantage",
        "name": "Alpha Vantage",
        "category": "MARKET",
        "base_url": "https://www.alphavantage.co/query",
        "requires_api_key": True,
        "rate_limit_per_min": 5,
        "freshness_threshold_sec": 300,
        "documentation_url": "https://www.alphavantage.co/documentation/",
        "notes": "Free tier has strict per-minute and daily call caps; intraday intervals may require premium tier.",
    },
    {
        "provider_id": "metals_dev",
        "name": "Metals.Dev Gold Spot",
        "category": "MARKET",
        "base_url": "https://api.metals.dev/v1/latest",
        "requires_api_key": True,
        "rate_limit_per_min": 2,
        "freshness_threshold_sec": 120,
        "documentation_url": "https://metals.dev",
        "notes": "Free tier offers 100 req/month for XAUUSD spot snapshot (USD/toz).",
    },
    {
        "provider_id": "yahoo_finance",
        "name": "Yahoo Finance Chart Feed (Free Delay)",
        "category": "MARKET",
        "base_url": "https://query1.finance.yahoo.com",
        "requires_api_key": False,
        "rate_limit_per_min": 30,
        "freshness_threshold_sec": 900,
        "documentation_url": "https://finance.yahoo.com/",
        "notes": "Free delayed public market quote & OHLCV for GC=F, GLD, ^TNX, DX-Y.NYB (clearly labeled).",
    },
    {
        "provider_id": "mt5_bridge",
        "name": "Local MetaTrader 5 Bridge",
        "category": "BRIDGE",
        "base_url": "local://mt5",
        "requires_api_key": False,
        "rate_limit_per_min": 120,
        "freshness_threshold_sec": 60,
        "documentation_url": "https://www.mql5.com/en/docs/python_metatrader5",
        "notes": "Optional read-only local broker bridge. Order execution disabled by design.",
    },
    {
        "provider_id": "fred",
        "name": "FRED (Federal Reserve Economic Data)",
        "category": "MACRO",
        "base_url": "https://api.stlouisfed.org/fred",
        "requires_api_key": True,
        "rate_limit_per_min": 60,
        "freshness_threshold_sec": 86400,
        "documentation_url": "https://fred.stlouisfed.org/docs/api/fred/",
        "notes": "Official St. Louis Fed macro series (CPI, Core CPI, PCE, FedFunds, DGS10, DFII10, UNRATE, PAYEMS, T10YIE).",
    },
    {
        "provider_id": "rss_news",
        "name": "Official & Public Financial RSS",
        "category": "NEWS",
        "base_url": "https://www.federalreserve.gov/feeds/press_all.xml",
        "requires_api_key": False,
        "rate_limit_per_min": 20,
        "freshness_threshold_sec": 1800,
        "documentation_url": "https://www.federalreserve.gov/feeds/feeds.htm",
        "notes": "Aggregates official Federal Reserve, BLS/Treasury & public market RSS without ToS scraping.",
    },
    {
        "provider_id": "calendar_store",
        "name": "Economic Calendar (Official / CSV / Manual)",
        "category": "CALENDAR",
        "base_url": "local://calendar",
        "requires_api_key": False,
        "rate_limit_per_min": 60,
        "freshness_threshold_sec": 86400,
        "documentation_url": "",
        "notes": "Supports CSV import, manual entry, and official release schedules without fabricated forecasts.",
    },
    {
        "provider_id": "deepseek",
        "name": "DeepSeek API",
        "category": "AI",
        "base_url": "https://api.deepseek.com",
        "requires_api_key": True,
        "rate_limit_per_min": 20,
        "freshness_threshold_sec": 300,
        "documentation_url": "https://api-docs.deepseek.com/",
        "notes": "Optional AI analyst provider.",
    },
    {
        "provider_id": "openai",
        "name": "OpenAI API",
        "category": "AI",
        "base_url": "https://api.openai.com/v1",
        "requires_api_key": True,
        "rate_limit_per_min": 20,
        "freshness_threshold_sec": 300,
        "documentation_url": "https://platform.openai.com/docs/",
        "notes": "Optional AI analyst provider.",
    },
    {
        "provider_id": "anthropic",
        "name": "Anthropic Claude API",
        "category": "AI",
        "base_url": "https://api.anthropic.com/v1",
        "requires_api_key": True,
        "rate_limit_per_min": 20,
        "freshness_threshold_sec": 300,
        "documentation_url": "https://docs.anthropic.com/",
        "notes": "Optional AI analyst provider.",
    },
    {
        "provider_id": "openrouter",
        "name": "OpenRouter API",
        "category": "AI",
        "base_url": "https://openrouter.ai/api/v1",
        "requires_api_key": True,
        "rate_limit_per_min": 20,
        "freshness_threshold_sec": 300,
        "documentation_url": "https://openrouter.ai/docs",
        "notes": "Optional AI analyst provider (default model: openrouter/free).",
    },
]


DEFAULT_SETTINGS = {
    "display_timezone": ("Asia/Jakarta", "Display timezone for UI tables and calendars"),
    "refresh_interval_sec": (60, "Frontend polling interval in seconds"),
    "signal_weights": ({"fundamental": 0.40, "technical": 0.35, "quantitative": 0.25}, "Initial research weighting parameters"),
    "min_signal_confidence": (0.55, "Minimum normalized confidence required to issue BUY/SELL scenario"),
}


def seed_reference_data(db: Session) -> None:
    """Insert missing reference rows cleanly without overwriting user data."""
    for item in DEFAULT_SYMBOLS:
        exists = db.query(MarketSymbol).filter_by(symbol=item["symbol"]).first()
        if not exists:
            db.add(MarketSymbol(**item))

    for prov in DEFAULT_PROVIDERS:
        exists = db.query(ProviderRegistry).filter_by(provider_id=prov["provider_id"]).first()
        if not exists:
            db.add(ProviderRegistry(**prov))
            db.flush()
            db.add(ProviderStatus(provider_id=prov["provider_id"], status="OFFLINE", last_error="Not yet polled"))

    for key, (val, desc) in DEFAULT_SETTINGS.items():
        exists = db.query(AppSetting).filter_by(key=key).first()
        if not exists:
            db.add(AppSetting(key=key, value_json=json.dumps(val), description=desc))

    db.commit()
