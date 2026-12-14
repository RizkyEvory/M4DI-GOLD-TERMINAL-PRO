# M4DI~UciH4 GOLD TERMINAL PRO (v1.0.0)

**Institutional Gold Market Intelligence & Analytical Decision-Support System**  
Author / Brand: **M4DI~UciH4** (`github.com/RizkyEvory`)  
Primary Instrument: **XAUUSD (Spot)** | Secondary Instrument: **GC (COMEX Gold Futures)**

> **Analytical Decision-Support Only:** This system never executes live broker orders, never fabricates prices, news, or economic forecasts, and withholds signals whenever data quality is `STALE`, `OFFLINE`, `UNVERIFIED`, or incomplete.

---

## Quick Start (Windows 11 Localhost)

1. Run **`install.bat`** once to initialize `.env`, create `.venv`, install pure-Python SQLAlchemy + FastAPI + NumPy/Pandas/SciPy dependencies, run Alembic SQLite migrations, and compile the React production bundle (`frontend/dist`).
2. Run **`start.bat`** to start the single-origin FastAPI server at **`http://127.0.0.1:8000`** and automatically open your browser.

---

## Core Architecture (Modular Monolith)

- **Backend**: Python + FastAPI + Uvicorn + Pydantic v2 + SQLAlchemy 2.0 + Alembic + Pandas/NumPy/SciPy + HTTPX + WebSockets + Pytest.
- **Database**: Local SQLite (`data/database/m4di_gold_terminal.db`) with **16 normalized tables**, UTC timestamps, foreign keys, WAL mode, and backup support.
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS + TradingView Lightweight Charts + Plotly Cartesian + Zustand + TanStack Query + Lucide Icons.

---

## 12 Application Modules

1. **COMMAND CENTER** — Modular overview grid (XAUUSD Spot, GC Futures, DXY, US10Y Nominal vs DFII10 Real Yield, active session, biases, news, calendar).
2. **MARKET** — Multi-timeframe Candlestick charts (`M1..W1` supported strictly by source availability), EMA overlays, S/R, CSV import, optional read-only MT5 bridge check.
3. **MACRO** — All 10 FRED series (`CPIAUCSL`, `CPILFESL`, `PCEPI`, `PCEPILFE`, `FEDFUNDS`, `DGS10`, `DFII10`, `UNRATE`, `PAYEMS`, `T10YIE`) with Observation vs Release date clarity.
4. **CALENDAR** — Economic release table (`Asia/Jakarta` default + switchable TZ), Impact/CCY filters, CSV import, manual events, official FOMC dates.
5. **NEWS** — Public/Official RSS aggregator (Federal Reserve, MarketWatch, Yahoo Finance) with SHA-256 deduplication and non-impact sentiment cues.
6. **TECHNICAL** — Closed-bar EMA 20/50/100/200, ATR 14, Rolling Vol, confirmed Swing BOS/CHoCH, S/R, breakout/range separation of provisional intrabar data.
7. **QUANT** — Synchronized Pearson/Spearman/Rolling correlations, volatility percentiles, Z-score anomalies, return histogram, max drawdown, reaction study.
8. **REGIME** — Deterministic 7-regime classifier with explicit evidence, thresholds, confidence, and invalidation rules.
9. **AI ANALYST** — Optional multi-provider integration (**DeepSeek**, **OpenAI**, **Anthropic Claude**) with untrusted-news isolation and strict no-fabrication guardrails.
10. **SIGNALS** — Weighted research model (`40% Fundamental / 35% Technical / 25% Quantitative`), bias vs setup vs entry separation, SL/TP/R:R, stale-data blocking.
11. **BACKTEST** — Zero look-ahead simulation (closed-bar signal -> next-bar open), spread/slippage/commission modeling, Train/Test & Walk-Forward folds (`is_hypothetical: true`).
12. **SETTINGS** — Backend-only masked API keys, provider health ping tester, cache clearing, SQLite backups, and audit logs.
