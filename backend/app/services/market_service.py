"""Market Data Service: strictly isolates XAUUSD Spot, COMEX Futures GC, GLD, DXY, and US10Y."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database.models import MarketCandle, MarketQuote, MarketSymbol
from backend.app.providers.base import ProviderResult
from backend.app.providers.gold_spot import AlphaVantageGoldAdapter, MetalsDevGoldAdapter
from backend.app.providers.mt5_bridge import Mt5LocalBridgeAdapter
from backend.app.providers.yahoo_market import YahooMarketAdapter
from backend.app.services.audit_service import record_provider_health
from backend.app.services.data_quality import QualityStatus, classify_freshness, validate_ohlcv_bar


av_adapter = AlphaVantageGoldAdapter()
md_adapter = MetalsDevGoldAdapter()
yf_adapter = YahooMarketAdapter()
mt5_adapter = Mt5LocalBridgeAdapter()


def _upsert_quote_db(db: Session, res: ProviderResult) -> None:
    if not res.data or res.data.get("price") is None:
        return
    sym = db.query(MarketSymbol).filter_by(symbol=res.symbol).first()
    if not sym:
        return
    q = MarketQuote(
        symbol_id=sym.id,
        provider_id=res.provider_id,
        bid=res.data.get("bid"),
        ask=res.data.get("ask"),
        price=float(res.data["price"]),
        daily_change=res.data.get("daily_change"),
        daily_change_pct=res.data.get("daily_change_pct"),
        price_type=str(res.data.get("price_type", "MID")),
        currency=str(res.data.get("currency", "USD")),
        source_timezone=str(res.data.get("timezone", "UTC")),
        data_quality_status=res.status.value,
        timestamp_utc=res.timestamp_utc or datetime.now(timezone.utc),
    )
    db.add(q)
    db.commit()


def _upsert_candles_db(db: Session, symbol: str, provider_id: str, timeframe: str, status: QualityStatus, candles: list[dict[str, Any]]) -> int:
    sym = db.query(MarketSymbol).filter_by(symbol=symbol).first()
    if not sym or not candles:
        return 0
    existing_ts = {
        row[0].replace(tzinfo=timezone.utc) if row[0].tzinfo is None else row[0].astimezone(timezone.utc)
        for row in db.query(MarketCandle.timestamp_utc)
        .filter_by(symbol_id=sym.id, provider_id=provider_id, timeframe=timeframe)
        .all()
    }
    inserted = 0
    for c in candles:
        ts: datetime = c["timestamp_utc"]
        ts_utc = ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)
        if ts_utc in existing_ts:
            continue
        db.add(
            MarketCandle(
                symbol_id=sym.id,
                provider_id=provider_id,
                timeframe=timeframe,
                timestamp_utc=ts_utc,
                open=float(c["open"]),
                high=float(c["high"]),
                low=float(c["low"]),
                close=float(c["close"]),
                volume=c.get("volume"),
                is_closed=bool(c.get("is_closed", True)),
                data_quality_status=status.value,
            )
        )
        existing_ts.add(ts_utc)
        inserted += 1
    if inserted:
        db.commit()
    return inserted


def _read_db_candles(db: Session, symbol: str, timeframe: str, limit: int) -> list[dict[str, Any]]:
    sym = db.query(MarketSymbol).filter_by(symbol=symbol).first()
    if not sym:
        return []
    rows = (
        db.query(MarketCandle)
        .filter_by(symbol_id=sym.id, timeframe=timeframe)
        .order_by(MarketCandle.timestamp_utc.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return [
        {
            "timestamp_utc": r.timestamp_utc.replace(tzinfo=timezone.utc) if r.timestamp_utc.tzinfo is None else r.timestamp_utc,
            "open": r.open,
            "high": r.high,
            "low": r.low,
            "close": r.close,
            "volume": r.volume,
            "is_closed": r.is_closed,
            "provider_id": r.provider_id,
        }
        for r in rows
    ]


def _read_latest_db_quote(db: Session, symbol: str) -> dict[str, Any] | None:
    sym = db.query(MarketSymbol).filter_by(symbol=symbol).first()
    if not sym:
        return None
    row = (
        db.query(MarketQuote)
        .filter_by(symbol_id=sym.id)
        .order_by(MarketQuote.timestamp_utc.desc(), MarketQuote.id.desc())
        .first()
    )
    if not row:
        return None
    ts = row.timestamp_utc.replace(tzinfo=timezone.utc) if row.timestamp_utc.tzinfo is None else row.timestamp_utc
    quality = classify_freshness(ts, is_intentionally_delayed=(row.provider_id == "yahoo_finance"))
    return {
        "symbol": symbol,
        "display_name": sym.display_name,
        "instrument_type": sym.instrument_type,
        "provider_id": row.provider_id,
        "price": row.price,
        "bid": row.bid,
        "ask": row.ask,
        "daily_change": row.daily_change,
        "daily_change_pct": row.daily_change_pct,
        "price_type": row.price_type,
        "currency": row.currency,
        "timezone": "UTC",
        "data_quality_status": quality.value,
        "timestamp_utc": ts.isoformat(),
    }


async def get_instrument_candles(
    db: Session,
    *,
    symbol: str,
    timeframe: str = "D1",
    limit: int = 250,
    refresh: bool = True,
) -> dict[str, Any]:
    """Retrieve verified OHLCV candles strictly matching the requested symbol without cross-instrument substitution."""
    sym_row = db.query(MarketSymbol).filter_by(symbol=symbol).first()
    inst_type = sym_row.instrument_type if sym_row else "UNKNOWN"
    settings = get_settings()

    if refresh:
        res: ProviderResult | None = None
        if symbol == "XAUUSD":
            if settings.mt5_enabled:
                res = mt5_adapter.fetch_symbol_data("XAUUSD", timeframe=timeframe, count=limit)
                record_provider_health(db, "mt5_bridge", res.status.value, latency_ms=res.latency_ms, error=res.error)
            if res is None or not res.candles:
                if timeframe == "D1":
                    res = await av_adapter.fetch_daily_candles(limit=limit)
                    record_provider_health(db, "alpha_vantage", res.status.value, latency_ms=res.latency_ms, error=res.error)
                else:
                    return {
                        "symbol": "XAUUSD",
                        "instrument_type": "SPOT",
                        "timeframe": timeframe,
                        "provider_id": "alpha_vantage",
                        "data_quality_status": QualityStatus.OFFLINE.value,
                        "candles": _read_db_candles(db, "XAUUSD", timeframe, limit),
                        "limitations": [
                            f"XAUUSD Spot intraday ({timeframe}) requires MetaTrader5 local bridge or premium Alpha Vantage. Daily (D1) Spot or COMEX Futures (GC) can be selected without cross-labeling."
                        ],
                    }
        elif symbol in ("GC", "GLD", "DXY", "US10Y"):
            if settings.mt5_enabled and symbol in ("GC", "DXY"):
                mt5_res = mt5_adapter.fetch_symbol_data(symbol, timeframe=timeframe, count=limit)
                if mt5_res.candles:
                    res = mt5_res
                    record_provider_health(db, "mt5_bridge", res.status.value, latency_ms=res.latency_ms, error=res.error)
            if res is None or not res.candles:
                res = await yf_adapter.fetch_chart(symbol, timeframe=timeframe, limit=limit)
                record_provider_health(db, "yahoo_finance", res.status.value, latency_ms=res.latency_ms, error=res.error)

        if res is not None and res.candles:
            _upsert_candles_db(db, symbol, res.provider_id, timeframe, res.status, res.candles)
            _upsert_quote_db(db, res)
            return {
                "symbol": symbol,
                "instrument_type": res.instrument_type,
                "timeframe": timeframe,
                "provider_id": res.provider_id,
                "data_quality_status": res.status.value,
                "timestamp_utc": res.timestamp_utc.isoformat() if res.timestamp_utc else None,
                "candles": res.candles,
                "quote": res.data,
                "limitations": res.limitations,
                "error": res.error,
            }
        if res is not None and res.error:
            db_candles = _read_db_candles(db, symbol, timeframe, limit)
            last_ts = db_candles[-1]["timestamp_utc"] if db_candles else None
            q_stat = classify_freshness(last_ts, is_intentionally_delayed=True) if last_ts else QualityStatus.OFFLINE
            return {
                "symbol": symbol,
                "instrument_type": inst_type,
                "timeframe": timeframe,
                "provider_id": res.provider_id,
                "data_quality_status": q_stat.value,
                "timestamp_utc": last_ts.isoformat() if last_ts else None,
                "candles": db_candles,
                "limitations": res.limitations + ([f"Live fetch fallback to cached SQLite: {res.error}"] if db_candles else []),
                "error": res.error,
            }

    db_candles = _read_db_candles(db, symbol, timeframe, limit)
    last_ts = db_candles[-1]["timestamp_utc"] if db_candles else None
    q_stat = classify_freshness(last_ts, is_intentionally_delayed=True) if last_ts else QualityStatus.OFFLINE
    return {
        "symbol": symbol,
        "instrument_type": inst_type,
        "timeframe": timeframe,
        "provider_id": db_candles[-1]["provider_id"] if db_candles else "sqlite_cache",
        "data_quality_status": q_stat.value,
        "timestamp_utc": last_ts.isoformat() if last_ts else None,
        "candles": db_candles,
        "limitations": ["Showing persisted SQLite historical bars."],
    }


async def get_all_key_quotes(db: Session, *, refresh: bool = True) -> dict[str, Any]:
    """Fetch XAUUSD Spot, COMEX GC Futures, DXY, and US10Y separately without silent substitution."""
    settings = get_settings()
    quotes: dict[str, Any] = {}

    # 1. XAUUSD Spot (Priority: MT5 Bridge -> Metals.Dev -> Alpha Vantage)
    spot_res: ProviderResult | None = None
    if refresh:
        if settings.mt5_enabled:
            spot_res = mt5_adapter.fetch_symbol_data("XAUUSD", timeframe="M15", count=20)
            record_provider_health(db, "mt5_bridge", spot_res.status.value, latency_ms=spot_res.latency_ms, error=spot_res.error)
        if (spot_res is None or spot_res.status == QualityStatus.OFFLINE) and settings.metals_dev_api_key.strip():
            spot_res = await md_adapter.fetch_spot_quote()
            record_provider_health(db, "metals_dev", spot_res.status.value, latency_ms=spot_res.latency_ms, error=spot_res.error)
        if spot_res is None or spot_res.status == QualityStatus.OFFLINE:
            spot_res = await av_adapter.fetch_spot_quote()
            record_provider_health(db, "alpha_vantage", spot_res.status.value, latency_ms=spot_res.latency_ms, error=spot_res.error)
        if spot_res.data.get("price") is not None:
            _upsert_quote_db(db, spot_res)

    if spot_res and spot_res.data.get("price") is not None:
        quotes["XAUUSD"] = {
            **spot_res.data,
            "provider_id": spot_res.provider_id,
            "data_quality_status": spot_res.status.value,
            "timestamp_utc": spot_res.timestamp_utc.isoformat() if spot_res.timestamp_utc else None,
            "limitations": spot_res.limitations,
        }
    else:
        cached_xau = _read_latest_db_quote(db, "XAUUSD")
        quotes["XAUUSD"] = cached_xau or {
            "symbol": "XAUUSD",
            "instrument_type": "SPOT",
            "provider_id": spot_res.provider_id if spot_res else "alpha_vantage",
            "price": None,
            "data_quality_status": QualityStatus.OFFLINE.value,
            "error": spot_res.error if spot_res else "No Spot Gold provider configured.",
            "limitations": ["XAUUSD Spot requires Alpha Vantage API key or local MT5 bridge. Never silently replaced by Futures."],
        }

    # 2. GC Futures, DXY, US10Y via Yahoo Finance (explicitly labeled delayed)
    for sym in ("GC", "DXY", "US10Y"):
        if refresh:
            yf_res = await yf_adapter.fetch_chart(sym, timeframe="D1", limit=30)
            record_provider_health(db, "yahoo_finance", yf_res.status.value, latency_ms=yf_res.latency_ms, error=yf_res.error)
            if yf_res.data.get("price") is not None:
                _upsert_quote_db(db, yf_res)
                _upsert_candles_db(db, sym, yf_res.provider_id, "D1", yf_res.status, yf_res.candles)
                quotes[sym] = {
                    **yf_res.data,
                    "provider_id": yf_res.provider_id,
                    "data_quality_status": yf_res.status.value,
                    "timestamp_utc": yf_res.timestamp_utc.isoformat() if yf_res.timestamp_utc else None,
                    "limitations": yf_res.limitations,
                }
                continue
        cached = _read_latest_db_quote(db, sym)
        quotes[sym] = cached or {
            "symbol": sym,
            "instrument_type": "FUTURES" if sym == "GC" else "INDEX" if sym == "DXY" else "YIELD",
            "provider_id": "yahoo_finance",
            "price": None,
            "data_quality_status": QualityStatus.OFFLINE.value,
            "error": f"{sym} quote currently unavailable.",
        }

    return quotes


def import_candles_csv(db: Session, *, symbol: str, timeframe: str, csv_text: str, source_label: str = "csv_manual") -> tuple[int, list[str]]:
    """Allow manual CSV candle import (e.g. official DXY or broker history) with strict OHLC checks."""
    reader = csv.DictReader(io.StringIO(csv_text))
    parsed: list[dict[str, Any]] = []
    errors: list[str] = []

    for idx, row in enumerate(reader, start=1):
        ts_raw = (row.get("timestamp_utc") or row.get("date") or row.get("time") or "").strip()
        if not ts_raw:
            errors.append(f"Row {idx}: missing timestamp_utc/date")
            continue
        try:
            if len(ts_raw) == 10:
                ts = datetime.strptime(ts_raw, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            else:
                ts = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
                ts = ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)
            o = float(row["open"])
            h = float(row["high"])
            l = float(row["low"])
            c = float(row["close"])
            v = float(row["volume"]) if row.get("volume") else None
        except Exception as exc:
            errors.append(f"Row {idx}: parse error ({type(exc).__name__})")
            continue

        if not validate_ohlcv_bar(o, h, l, c):
            errors.append(f"Row {idx}: invalid OHLC invariants")
            continue

        parsed.append({"timestamp_utc": ts, "open": o, "high": h, "low": l, "close": c, "volume": v, "is_closed": True})

    inserted = _upsert_candles_db(db, symbol, source_label, timeframe, QualityStatus.UNVERIFIED, parsed)
    return inserted, errors
