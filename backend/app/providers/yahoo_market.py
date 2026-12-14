"""Yahoo Finance public chart adapter for COMEX Gold Futures (GC), Gold ETF (GLD), DXY, and US10Y."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

import httpx

from backend.app.providers.base import ProviderResult
from backend.app.services.data_quality import (
    QualityStatus,
    classify_freshness,
    global_cache,
    global_rate_limiter,
    retry_async,
    validate_ohlcv_bar,
)

# Strictly preserves distinct instrument identity (never labels GC=F as XAUUSD Spot)
YAHOO_INSTRUMENTS: dict[str, dict[str, Any]] = {
    "GC": {"yahoo_ticker": "GC=F", "instrument_type": "FUTURES", "scale": 1.0, "label": "COMEX Gold Futures"},
    "GLD": {"yahoo_ticker": "GLD", "instrument_type": "ETF", "scale": 1.0, "label": "SPDR Gold Shares ETF"},
    "DXY": {"yahoo_ticker": "DX-Y.NYB", "instrument_type": "INDEX", "scale": 1.0, "label": "ICE US Dollar Index (Delayed Feed)"},
    "US10Y": {"yahoo_ticker": "^TNX", "instrument_type": "YIELD", "scale": 0.1, "label": "US 10Y Treasury Yield (%)"},
}

TF_TO_YAHOO: dict[str, tuple[str, str]] = {
    "M1": ("1m", "5d"),
    "M5": ("5m", "1mo"),
    "M15": ("15m", "1mo"),
    "M30": ("30m", "1mo"),
    "H1": ("60m", "3mo"),
    "D1": ("1d", "2y"),
    "W1": ("1wk", "5y"),
}


class YahooMarketAdapter:
    """Fetches delayed public OHLCV charts for Futures, ETF, DXY index, and 10Y Yield."""

    provider_id = "yahoo_finance"

    async def fetch_chart(self, symbol: str, timeframe: str = "H1", limit: int = 300) -> ProviderResult:
        meta = YAHOO_INSTRUMENTS.get(symbol)
        if not meta:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=symbol,
                instrument_type="UNKNOWN",
                status=QualityStatus.OFFLINE,
                error=f"Unsupported Yahoo Finance internal symbol: {symbol}",
            )

        if timeframe not in TF_TO_YAHOO:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=symbol,
                instrument_type=meta["instrument_type"],
                status=QualityStatus.OFFLINE,
                error=f"Timeframe {timeframe} is not natively supplied by Yahoo Finance (do not manufacture lower bars).",
                limitations=[f"Timeframe {timeframe} unavailable on Yahoo public feed."],
            )

        cache_key = f"yf:{symbol}:{timeframe}:{limit}"
        cached = global_cache.get(cache_key)
        if isinstance(cached, ProviderResult):
            return cached

        if not global_rate_limiter.allow(self.provider_id, 30):
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=symbol,
                instrument_type=meta["instrument_type"],
                status=QualityStatus.OFFLINE,
                error="Yahoo adapter rate limit reached.",
            )

        y_interval, y_range = TF_TO_YAHOO[timeframe]
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{meta['yahoo_ticker']}"
        t0 = time.perf_counter()

        try:
            async with httpx.AsyncClient(
                timeout=12.0,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) M4DI-Gold-Terminal/1.0"},
            ) as client:

                async def _call() -> httpx.Response:
                    return await client.get(url, params={"interval": y_interval, "range": y_range})

                resp = await retry_async(_call, retries=2)
                resp.raise_for_status()
                payload: dict[str, Any] = resp.json()
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=symbol,
                instrument_type=meta["instrument_type"],
                status=QualityStatus.OFFLINE,
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                error=f"Yahoo Finance request failed: {type(exc).__name__}",
            )

        latency = round((time.perf_counter() - t0) * 1000, 1)
        chart_list = (payload.get("chart") or {}).get("result") or []
        if not chart_list:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=symbol,
                instrument_type=meta["instrument_type"],
                status=QualityStatus.OFFLINE,
                latency_ms=latency,
                error="Empty Yahoo Finance chart response.",
            )

        result = chart_list[0]
        timestamps = result.get("timestamp") or []
        quote_block = ((result.get("indicators") or {}).get("quote") or [{}])[0]
        opens = quote_block.get("open") or []
        highs = quote_block.get("high") or []
        lows = quote_block.get("low") or []
        closes = quote_block.get("close") or []
        volumes = quote_block.get("volume") or []
        scale = float(meta["scale"])

        candles: list[dict[str, Any]] = []
        for idx, ts_sec in enumerate(timestamps):
            try:
                o_raw, h_raw, l_raw, c_raw = opens[idx], highs[idx], lows[idx], closes[idx]
                if None in (o_raw, h_raw, l_raw, c_raw):
                    continue
                o, h, l, c = float(o_raw) * scale, float(h_raw) * scale, float(l_raw) * scale, float(c_raw) * scale
                if not validate_ohlcv_bar(o, h, l, c):
                    continue
                v = float(volumes[idx]) if idx < len(volumes) and volumes[idx] is not None else None
                candles.append(
                    {
                        "timestamp_utc": datetime.fromtimestamp(int(ts_sec), tz=timezone.utc),
                        "open": round(o, 5),
                        "high": round(h, 5),
                        "low": round(l, 5),
                        "close": round(c, 5),
                        "volume": v,
                        "is_closed": True,
                    }
                )
            except (IndexError, TypeError, ValueError):
                continue

        if not candles:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=symbol,
                instrument_type=meta["instrument_type"],
                status=QualityStatus.UNVERIFIED,
                latency_ms=latency,
                error="No valid OHLCV bars parsed from Yahoo response.",
            )

        candles = candles[-limit:]
        last_bar = candles[-1]
        prev_close = float((result.get("meta") or {}).get("chartPreviousClose") or candles[-2]["close"] if len(candles) > 1 else last_bar["close"])
        if meta["scale"] != 1.0 and (result.get("meta") or {}).get("chartPreviousClose") is not None:
            prev_close = float((result.get("meta") or {})["chartPreviousClose"]) * scale

        daily_change = round(last_bar["close"] - prev_close, 4)
        daily_change_pct = round((daily_change / prev_close) * 100.0, 3) if prev_close else None

        delayed_limit = 86400 * 4 if timeframe in ("D1", "W1") else 1800
        status = classify_freshness(
            last_bar["timestamp_utc"],
            is_intentionally_delayed=True,
            delayed_threshold_sec=delayed_limit,
        )

        res = ProviderResult(
            provider_id=self.provider_id,
            symbol=symbol,
            instrument_type=meta["instrument_type"],
            status=status,
            timestamp_utc=last_bar["timestamp_utc"],
            latency_ms=latency,
            candles=candles,
            data={
                "symbol": symbol,
                "yahoo_ticker": meta["yahoo_ticker"],
                "label": meta["label"],
                "instrument_type": meta["instrument_type"],
                "price": last_bar["close"],
                "daily_change": daily_change,
                "daily_change_pct": daily_change_pct,
                "price_type": "DELAYED_PUBLIC_FEED",
                "currency": "USD" if meta["instrument_type"] != "YIELD" else "PCT",
                "timezone": "UTC",
            },
            limitations=[f"{meta['label']} via Yahoo public chart feed (delayed; not official XAUUSD Spot)."],
        )
        global_cache.set(cache_key, res, ttl_sec=60)
        return res
