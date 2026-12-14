# API Reference — M4DI~UciH4 GOLD TERMINAL PRO

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | System & SQLite connectivity health check |
| `WS` | `/ws/telemetry` | Periodic 15s cached market quote telemetry push |
| `GET` | `/api/command-center` | Runs full intelligence pipeline + quotes + latest news + upcoming events |
| `GET` | `/api/market/symbols` | Lists registered distinct instruments (`XAUUSD`, `GC`, `GLD`, `DXY`, `US10Y`, `US10Y_REAL`) |
| `GET` | `/api/market/quotes` | Fetches Spot, Futures, DXY, US10Y quotes with `LIVE/DELAYED/STALE/OFFLINE` quality tags |
| `GET` | `/api/market/candles` | Fetches or reads cached OHLCV bars (`M1..W1` strictly where supported) |
| `POST` | `/api/market/import-csv` | Imports validated OHLCV CSV rows into SQLite |
| `GET` | `/api/market/mt5-status` | Checks optional local MetaTrader 5 read-only terminal bridge |
| `GET` | `/api/macro` | Syncs/returns all 10 FRED macro series (`CPIAUCSL`, `DFII10`, etc.) |
| `GET` | `/api/news` | Aggregates/filters deduplicated public RSS financial news |
| `GET` | `/api/calendar` | Returns economic events filtered by `impact` and `currency` |
| `POST` | `/api/calendar/events` | Creates a manual verified economic calendar event |
| `POST` | `/api/calendar/import-csv` | Imports economic events from CSV |
| `GET` | `/api/signals/history` | Retrieves reproducible deterministic signal history |
| `POST` | `/api/backtest/run` | Executes zero-lookahead historical + train/test + walk-forward simulation |
| `GET` | `/api/backtest/history` | Retrieves stored hypothetical backtest summaries |
| `GET` | `/api/ai/sessions` | Lists AI analyst conversation history |
| `POST` | `/api/ai/chat` | Queries DeepSeek / OpenAI / Anthropic with timestamped backend context |
| `GET` | `/api/system/providers` | Returns provider health, latency, usage count, and API-key configuration status |
| `POST` | `/api/system/providers/{id}/test` | Actively pings a specific provider adapter |
| `GET/POST` | `/api/system/settings` | Reads masked backend settings or saves `.env`/AppSetting keys safely |
| `POST` | `/api/system/backup` | Creates WAL-checkpointed SQLite backup under `data/backups/` |
| `GET` | `/api/system/backups` | Lists available local SQLite backups |
| `POST` | `/api/system/cache/clear` | Flushes in-memory TTL request cache |
| `GET` | `/api/system/logs` | Returns structured system audit logs |
