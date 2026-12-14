# Architecture — M4DI~UciH4 GOLD TERMINAL PRO

## Modular Monolith Design

```
REACT + TYPESCRIPT SPA (frontend/dist served single-origin on 127.0.0.1:8000)
   ├── Zustand State (activeModule, activeSymbol, activeTimeframe, displayTimezone)
   ├── TanStack Query + /ws/telemetry WebSocket client
   └── Lightweight Charts (OHLC + EMA + S/R) & Plotly Cartesian (Macro, Histograms, Equity)
         │
         ▼
FASTAPI BACKEND (127.0.0.1:8000)
   ├── API Routers (routes_market.py, routes_intelligence.py, routes_ai_system.py)
   ├── Data Quality Engine (freshness thresholds, TTL cache, sliding-window rate limiter, exponential retries)
   ├── Provider Adapters (Alpha Vantage, Yahoo Finance, MT5 Read-Only Bridge, FRED, Public RSS, Calendar CSV/FOMC)
   ├── Deterministic Engines (Fundamental, Technical Closed-Bar, Synchronized Quant, 7-Regime, Signal & Risk, Walk-Forward Backtest)
   ├── Optional AI Analyst (DeepSeek, OpenAI, Anthropic — untrusted news sandboxed)
   └── SQLite + SQLAlchemy 2.0 + Alembic Migrations (16 normalized tables, WAL mode, FK enforcement)
```

## Security Posture
- Default binding strictly restricted to `127.0.0.1:8000`.
- `CORSMiddleware` allows only localhost origins (`127.0.0.1` / `localhost`).
- Private API keys live exclusively in `.env` and backend memory; `/api/system/settings` returns masked strings (`abc***xyz`).
- External RSS HTML is stripped and unescaped prior to storage/rendering; AI prompts isolate news inside `<untrusted_external_news>` delimiters.
