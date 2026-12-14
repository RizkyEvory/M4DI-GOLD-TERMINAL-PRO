# Test Report — M4DI~UciH4 GOLD TERMINAL PRO v1.0.0

## 1. Backend Test Suite (`pytest`)
Command executed: `.\.venv\Scripts\python.exe -m pytest backend/app/tests -v`  
Result: **17 passed in 5.93s** (0 failed)

### Coverage Breakdown (All 15+ Mandatory Scenarios)
1. Missing Alpha Vantage API key -> returns `OFFLINE` cleanly (`test_1_missing_api_key_alpha_vantage`)
2. Invalid OpenAI/AI key (401) -> returns structured offline error without crash (`test_2_invalid_api_key_ai_provider`)
3. API timeout (`httpx.TimeoutException`) -> handled gracefully with retries (`test_3_api_timeout_handled_gracefully`)
4. Rate limiter (`ProviderRateLimiter`) enforces per-minute request cap (`test_4_rate_limiter_enforces_cap`)
5. Empty provider response -> classified `UNVERIFIED` (`test_5_empty_provider_response`)
6. Invalid OHLCV bars (zero/negative/high<close) rejected (`test_6_invalid_market_price_rejected`)
7. Freshness classification (`LIVE`, `DELAYED`, `STALE`) (`test_7_stale_market_data_classification`)
8. Missing economic series handled transparently (`test_8_missing_economic_data_handled`)
9. Duplicate RSS articles prevented via SHA-256 hash (`test_9_duplicate_news_prevention`)
10. AI provider offline leaves non-AI system fully functional (`test_10_ai_provider_offline_does_not_crash`)
11. SQLite unavailable reports `DEGRADED` health safely (`test_11_sqlite_unavailable_reported_cleanly`)
12. Untrusted cross-origin headers blocked (`test_12_api_cors_restricts_untrusted_origin`)
13. Candle gaps handled with synchronized inner-join timestamps (`test_13_historical_candle_gaps_synchronized_correlation`)
14. Future/missing timestamps rejected (`UNVERIFIED` / skipped) (`test_14_invalid_timestamps_rejected`)
15. Signal Engine withholds `NO_SIGNAL` on `STALE` or incomplete bars (`test_15_signal_blocks_stale_and_incomplete_inputs`)
16. Technical excludes provisional intrabar candle; Backtester marks `is_hypothetical=True` with OOS/Walk-Forward (`test_16_technical_excludes_provisional_intrabar_and_backtest_is_hypothetical`)
17. FastAPI End-to-End integration across symbols, masked settings, CSV import, calendar upsert, providers, & SQLite backup (`test_api_integration_end_to_end`)

---

## 2. Frontend Unit Tests & Production Build
- **Vitest** (`npm test` inside `frontend/`): **3 passed (3)** (`App.test.tsx`: QualityBadge states, `Asia/Jakarta` UTC formatting, all 12 navigation modules + Settings routing)
- **TypeScript & Vite Build** (`npm run build`): `tsc -b` + `vite build` (`1640 modules transformed`, compiled cleanly to `frontend/dist/`)

---

## 3. Live Local Server Smoke Test (`http://127.0.0.1:8000`)
- `GET /`: `200 OK` (Single-origin React SPA served cleanly)
- `GET /api/health`: `200 OK` (`status: OK`, `database_ok: True`, `analytical_only: True`)
- `GET /api/command-center?symbol=GC&timeframe=D1&refresh=true`: `200 OK` in `18.99s` (`GC` delayed futures feed + `DXY` + FRED macro + RSS news + Technical + Regime + Signal engines verified end-to-end).
