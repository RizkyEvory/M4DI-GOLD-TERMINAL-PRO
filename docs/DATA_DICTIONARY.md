# Data Dictionary (16 Normalized SQLite Tables)

All timestamps are persisted internally in **UTC** and converted in the UI to **`Asia/Jakarta`** (or user-selected timezone).

1. **`market_symbols`**: Registry separating `SPOT` (`XAUUSD`), `FUTURES` (`GC`), `ETF` (`GLD`), `INDEX` (`DXY`), and `YIELD` (`US10Y`, `US10Y_REAL`).
2. **`market_quotes`**: Timestamped bid/ask/mid/price snapshots with `provider_id` and `data_quality_status`.
3. **`market_candles`**: Unique-constrained `(symbol_id, provider_id, timeframe, timestamp_utc)` OHLCV candles with `is_closed` separation.
4. **`provider_registry`**: Adapter metadata, rate limits, key requirements, and freshness thresholds.
5. **`provider_status`**: Periodic health checks, latency (ms), daily request counters, and sanitized error messages.
6. **`macro_series`**: FRED macro series (`observation_date` distinct from `release_date`, frequency, units).
7. **`economic_events`**: Scheduled events, `impact_level`, `actual`, `forecast`, `previous`, `revision`, and `source`.
8. **`news_articles`**: SHA-256 deduplicated RSS headlines (`content_hash`), publisher, URL, category, deterministic cue, `published_utc`.
9. **`analysis_results`**: Persisted JSON snapshots per engine (`FUNDAMENTAL`, `TECHNICAL`, `QUANT`, `REGIME`).
10. **`signal_history`**: Reproducible deterministic Signal & Risk outputs (`BULLISH`, `BEARISH`, `NEUTRAL`, `NO_SIGNAL`).
11. **`strategy_configs`**: Saved backtest parameter sets.
12. **`backtest_results`**: Simulated performance metrics (`is_hypothetical = true`, walk-forward & OOS summaries).
13. **`ai_sessions`**: AI analyst session metadata.
14. **`ai_messages`**: AI user/assistant message logs + token counts + context snapshots.
15. **`app_settings`**: Non-secret application configuration (display timezone, weights, refresh interval).
16. **`audit_logs`**: Component-level operational & security event log (no API secrets stored).
