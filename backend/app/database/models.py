"""Normalized 16-table SQLite schema for M4DI~UciH4 GOLD TERMINAL PRO."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.session import Base


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


# 1. market_symbols
class MarketSymbol(Base):
    __tablename__ = "market_symbols"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    instrument_type: Mapped[str] = mapped_column(String(32), nullable=False)  # SPOT, FUTURES, INDEX, YIELD, ETF
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="USD")
    exchange: Mapped[str] = mapped_column(String(64), nullable=False, default="OTC")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    quotes: Mapped[list["MarketQuote"]] = relationship(back_populates="symbol_ref", cascade="all, delete-orphan")
    candles: Mapped[list["MarketCandle"]] = relationship(back_populates="symbol_ref", cascade="all, delete-orphan")


# 2. market_quotes
class MarketQuote(Base):
    __tablename__ = "market_quotes"
    __table_args__ = (Index("ix_market_quotes_sym_ts", "symbol_id", "timestamp_utc"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol_id: Mapped[int] = mapped_column(ForeignKey("market_symbols.id", ondelete="CASCADE"), nullable=False)
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bid: Mapped[float | None] = mapped_column(Float, nullable=True)
    ask: Mapped[float | None] = mapped_column(Float, nullable=True)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    daily_change: Mapped[float | None] = mapped_column(Float, nullable=True)
    daily_change_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_type: Mapped[str] = mapped_column(String(32), nullable=False, default="MID")
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="USD")
    source_timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    data_quality_status: Mapped[str] = mapped_column(String(24), nullable=False, default="UNVERIFIED")
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    updated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    symbol_ref: Mapped["MarketSymbol"] = relationship(back_populates="quotes")


# 3. market_candles
class MarketCandle(Base):
    __tablename__ = "market_candles"
    __table_args__ = (
        UniqueConstraint("symbol_id", "provider_id", "timeframe", "timestamp_utc", name="uq_candle_sym_prov_tf_ts"),
        Index("ix_market_candles_lookup", "symbol_id", "timeframe", "timestamp_utc"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol_id: Mapped[int] = mapped_column(ForeignKey("market_symbols.id", ondelete="CASCADE"), nullable=False)
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False)  # M1, M5, M15, M30, H1, H4, D1, W1
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    open: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_closed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    data_quality_status: Mapped[str] = mapped_column(String(24), nullable=False, default="UNVERIFIED")
    updated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    symbol_ref: Mapped["MarketSymbol"] = relationship(back_populates="candles")


# 4. provider_registry
class ProviderRegistry(Base):
    __tablename__ = "provider_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)  # MARKET, MACRO, NEWS, CALENDAR, AI, BRIDGE
    base_url: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    requires_api_key: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rate_limit_per_min: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    freshness_threshold_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    documentation_url: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    statuses: Mapped[list["ProviderStatus"]] = relationship(back_populates="provider_ref", cascade="all, delete-orphan")


# 5. provider_status
class ProviderStatus(Base):
    __tablename__ = "provider_status"
    __table_args__ = (Index("ix_provider_status_pid_ts", "provider_id", "checked_at_utc"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_id: Mapped[str] = mapped_column(ForeignKey("provider_registry.provider_id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OFFLINE")  # LIVE, DELAYED, STALE, OFFLINE, UNVERIFIED
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    requests_today: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str] = mapped_column(Text, nullable=False, default="")
    last_success_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    checked_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    provider_ref: Mapped["ProviderRegistry"] = relationship(back_populates="statuses")


# 6. macro_series
class MacroSeries(Base):
    __tablename__ = "macro_series"
    __table_args__ = (
        UniqueConstraint("series_id", "observation_date", name="uq_macro_series_obs"),
        Index("ix_macro_series_lookup", "series_id", "observation_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    series_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # CPIAUCSL, DGS10, DFII10, etc.
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False, default="fred")
    observation_date: Mapped[str] = mapped_column(String(16), nullable=False)  # YYYY-MM-DD
    release_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    previous_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    frequency: Mapped[str] = mapped_column(String(32), nullable=False, default="Daily")
    units: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    data_quality_status: Mapped[str] = mapped_column(String(24), nullable=False, default="LIVE")
    updated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


# 7. economic_events
class EconomicEvent(Base):
    __tablename__ = "economic_events"
    __table_args__ = (
        UniqueConstraint("event_name", "currency", "scheduled_utc", "source", name="uq_econ_event"),
        Index("ix_econ_event_ts", "scheduled_utc", "impact_level"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_name: Mapped[str] = mapped_column(String(200), nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="USD")
    country: Mapped[str] = mapped_column(String(64), nullable=False, default="US")
    scheduled_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    impact_level: Mapped[str] = mapped_column(String(16), nullable=False, default="MEDIUM")  # HIGH, MEDIUM, LOW
    actual: Mapped[str | None] = mapped_column(String(64), nullable=True)
    forecast: Mapped[str | None] = mapped_column(String(64), nullable=True)
    previous: Mapped[str | None] = mapped_column(String(64), nullable=True)
    revision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="manual")
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


# 8. news_articles
class NewsArticle(Base):
    __tablename__ = "news_articles"
    __table_args__ = (Index("ix_news_pub_ts", "published_utc", "category"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(350), nullable=False)
    publisher: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="Global financial markets")
    related_instruments: Mapped[str] = mapped_column(String(120), nullable=False, default="XAUUSD")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sentiment_label: Mapped[str] = mapped_column(String(24), nullable=False, default="UNCLASSIFIED")
    sentiment_source: Mapped[str] = mapped_column(String(32), nullable=False, default="DETERMINISTIC")
    published_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fetched_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


# 9. analysis_results
class AnalysisResult(Base):
    __tablename__ = "analysis_results"
    __table_args__ = (Index("ix_analysis_engine_ts", "engine_name", "symbol", "created_at_utc"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    engine_name: Mapped[str] = mapped_column(String(64), nullable=False)  # FUNDAMENTAL, TECHNICAL, QUANT, REGIME
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, default="XAUUSD")
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False, default="H1")
    classification: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    normalized_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_quality_status: Mapped[str] = mapped_column(String(24), nullable=False, default="UNVERIFIED")
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


# 10. signal_history
class SignalHistory(Base):
    __tablename__ = "signal_history"
    __table_args__ = (Index("ix_signal_sym_ts", "symbol", "timeframe", "created_at_utc"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, default="XAUUSD")
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False, default="H1")
    bar_timestamp_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    signal_output: Mapped[str] = mapped_column(String(24), nullable=False)  # BULLISH, BEARISH, NEUTRAL, NO_SIGNAL
    directional_bias: Mapped[str] = mapped_column(String(24), nullable=False)
    setup_status: Mapped[str] = mapped_column(String(32), nullable=False)
    fundamental_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    technical_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    quant_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    entry_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    take_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_reward: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_quality_status: Mapped[str] = mapped_column(String(24), nullable=False, default="UNVERIFIED")
    rationale_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


# 11. strategy_configs
class StrategyConfig(Base):
    __tablename__ = "strategy_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, default="XAUUSD")
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False, default="H1")
    params_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    backtests: Mapped[list["BacktestResult"]] = relationship(back_populates="strategy_ref")


# 12. backtest_results
class BacktestResult(Base):
    __tablename__ = "backtest_results"
    __table_args__ = (Index("ix_backtest_created", "created_at_utc"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    strategy_id: Mapped[int | None] = mapped_column(ForeignKey("strategy_configs.id", ondelete="SET NULL"), nullable=True)
    strategy_name: Mapped[str] = mapped_column(String(120), nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False)
    total_trades: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    win_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    profit_factor: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    max_drawdown_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    expectancy_r: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_r_multiple: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_hypothetical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    strategy_ref: Mapped["StrategyConfig | None"] = relationship(back_populates="backtests")


# 13. ai_sessions
class AiSession(Base):
    __tablename__ = "ai_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="Gold Research Session")
    provider_id: Mapped[str] = mapped_column(String(32), nullable=False, default="deepseek")
    model_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    messages: Mapped[list["AiMessage"]] = relationship(back_populates="session_ref", cascade="all, delete-orphan")


# 14. ai_messages
class AiMessage(Base):
    __tablename__ = "ai_messages"
    __table_args__ = (Index("ix_ai_msg_sess_ts", "session_id", "created_at_utc"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("ai_sessions.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # system, user, assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    context_snapshot_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    session_ref: Mapped["AiSession"] = relationship(back_populates="messages")


# 15. app_settings
class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    updated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


# 16. audit_logs
class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_ts", "created_at_utc", "severity"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    component: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="INFO")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
