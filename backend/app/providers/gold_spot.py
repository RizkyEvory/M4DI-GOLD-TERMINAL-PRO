"""Alpha Vantage Gold Spot (XAUUSD) adapter with strict tier-limitation transparency."""

from __future__ import annotations

import math
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from backend.app.config import get_settings
from backend.app.providers.base import ProviderResult
from backend.app.services.data_quality import (
    QualityStatus,
    classify_freshness,
    global_cache,
    global_rate_limiter,
    retry_async,
    validate_ohlcv_bar,
)


class AlphaVantageGoldAdapter:
    """Fetches authentic XAU/USD spot quotes and daily OHLC from Alpha Vantage."""

    provider_id = "alpha_vantage"
    base_url = "https://www.alphavantage.co/query"

    async def fetch_spot_quote(self) -> ProviderResult:
        settings = get_settings()
        if not settings.alpha_vantage_api_key.strip():
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                error="ALPHA_VANTAGE_API_KEY is not configured.",
                limitations=["Configure ALPHA_VANTAGE_API_KEY or enable MT5 local bridge for Spot XAUUSD."],
            )

        cache_key = "av:xauusd:spot"
        cached = global_cache.get(cache_key)
        if isinstance(cached, ProviderResult):
            return cached

        if not global_rate_limiter.allow(self.provider_id, 5):
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                error="Alpha Vantage rate limit (5 req/min) reached.",
            )

        t0 = time.perf_counter()
        params = {
            "function": "GOLD_SILVER_SPOT",
            "symbol": "GOLD",
            "apikey": settings.alpha_vantage_api_key.strip(),
        }

        try:
            async with httpx.AsyncClient(timeout=12.0) as client:

                async def _call() -> httpx.Response:
                    return await client.get(self.base_url, params=params)

                resp = await retry_async(_call, retries=2)
                resp.raise_for_status()
                payload: dict[str, Any] = resp.json()
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                error=f"Alpha Vantage request failed: {type(exc).__name__}",
            )

        latency = round((time.perf_counter() - t0) * 1000, 1)
        if "Note" in payload or "Information" in payload or "Error Message" in payload:
            msg = str(
                payload.get("Note")
                or payload.get("Information")
                or payload.get("Error Message")
                or "API limit message"
            )
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                latency_ms=latency,
                error=msg[:240],
            )

        price: float | None = None
        bid: float | None = None
        ask: float | None = None
        raw_ts = ""
        price_type = "GOLD_SILVER_SPOT"
        nominal = "XAUUSD"

        if payload.get("price") is not None:
            try:
                price = float(payload["price"])
            except (TypeError, ValueError):
                price = None
            raw_ts = str(payload.get("timestamp", "")).strip()
            nominal = str(payload.get("nominal") or "XAUUSD").strip().upper()
        else:
            rate_block = payload.get("Realtime Currency Exchange Rate")
            if isinstance(rate_block, dict) and rate_block.get("5. Exchange Rate"):
                try:
                    price = float(rate_block["5. Exchange Rate"])
                    bid = float(rate_block["8. Bid Price"]) if rate_block.get("8. Bid Price") else None
                    ask = float(rate_block["9. Ask Price"]) if rate_block.get("9. Ask Price") else None
                except (TypeError, ValueError):
                    price = None
                raw_ts = str(rate_block.get("6. Last Refreshed", "")).strip()
                price_type = "SPOT_EXCHANGE_RATE"

        if price is None or not math.isfinite(price) or price <= 0:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.UNVERIFIED,
                latency_ms=latency,
                error="Empty or invalid Alpha Vantage spot gold payload.",
            )

        ts_utc = self._parse_av_timestamp(raw_ts)
        status = classify_freshness(ts_utc, source_verified=ts_utc is not None)

        res = ProviderResult(
            provider_id=self.provider_id,
            symbol="XAUUSD",
            instrument_type="SPOT",
            status=status,
            timestamp_utc=ts_utc,
            latency_ms=latency,
            data={
                "symbol": "XAUUSD",
                "nominal": nominal,
                "instrument_type": "SPOT",
                "price": price,
                "bid": bid,
                "ask": ask,
                "price_type": price_type,
                "currency": "USD",
                "timezone": "UTC",
            },
            limitations=[
                "Alpha Vantage GOLD_SILVER_SPOT provides spot price snapshot without bid/ask spread; daily OHLC uses FX_DAILY (intraday requires premium)."
            ],
        )
        global_cache.set(cache_key, res, ttl_sec=settings.cache_ttl_sec)
        return res

    async def fetch_daily_candles(self, limit: int = 200) -> ProviderResult:
        settings = get_settings()
        if not settings.alpha_vantage_api_key.strip():
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                error="ALPHA_VANTAGE_API_KEY is not configured.",
            )

        cache_key = f"av:xauusd:D1:{limit}"
        cached = global_cache.get(cache_key)
        if isinstance(cached, ProviderResult):
            return cached

        if not global_rate_limiter.allow(self.provider_id, 5):
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                error="Alpha Vantage rate limit reached.",
            )

        t0 = time.perf_counter()
        params = {
            "function": "FX_DAILY",
            "from_symbol": "XAU",
            "to_symbol": "USD",
            "outputsize": "compact" if limit <= 100 else "full",
            "apikey": settings.alpha_vantage_api_key.strip(),
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:

                async def _call() -> httpx.Response:
                    return await client.get(self.base_url, params=params)

                resp = await retry_async(_call, retries=2)
                resp.raise_for_status()
                payload: dict[str, Any] = resp.json()
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                error=f"Alpha Vantage daily history failed: {type(exc).__name__}",
            )

        latency = round((time.perf_counter() - t0) * 1000, 1)
        series = payload.get("Time Series FX (Daily)")
        if not isinstance(series, dict) or not series:
            msg = str(payload.get("Note") or payload.get("Information") or "No daily series returned.")
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                latency_ms=latency,
                error=msg[:240],
            )

        candles: list[dict[str, Any]] = []
        for date_str in sorted(series.keys())[-limit:]:
            bar = series[date_str]
            o = float(bar["1. open"])
            h = float(bar["2. high"])
            l = float(bar["3. low"])
            c = float(bar["4. close"])
            if not validate_ohlcv_bar(o, h, l, c):
                continue
            ts = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            candles.append(
                {
                    "timestamp_utc": ts,
                    "open": o,
                    "high": h,
                    "low": l,
                    "close": c,
                    "volume": None,
                    "is_closed": True,
                }
            )

        latest_ts = candles[-1]["timestamp_utc"] if candles else None
        status = classify_freshness(
            latest_ts,
            is_intentionally_delayed=True,
            delayed_threshold_sec=86400 * 5,
        )
        res = ProviderResult(
            provider_id=self.provider_id,
            symbol="XAUUSD",
            instrument_type="SPOT",
            status=status,
            timestamp_utc=latest_ts,
            latency_ms=latency,
            candles=candles,
            limitations=["Daily candles only; lower timeframes are NOT manufactured from daily bars."],
        )
        global_cache.set(cache_key, res, ttl_sec=300)
        return res

    @staticmethod
    def _parse_av_timestamp(raw_ts: str) -> datetime | None:
        if not raw_ts:
            return None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(raw_ts, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
        try:
            dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None


class MetalsDevGoldAdapter:
    """Fetches real-time/latest Gold Spot (XAUUSD) snapshot from Metals.Dev API."""

    provider_id = "metals_dev"
    base_url = "https://api.metals.dev/v1/latest"

    async def fetch_spot_quote(self) -> ProviderResult:
        settings = get_settings()
        api_key = settings.metals_dev_api_key.strip()
        if not api_key:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                error="METALS_DEV_API_KEY is not configured.",
                limitations=["Configure METALS_DEV_API_KEY (https://metals.dev) for Spot XAUUSD snapshot."],
            )

        cache_key = "metalsdev:xauusd:spot"
        cached = global_cache.get(cache_key)
        if isinstance(cached, ProviderResult):
            return cached

        # Protect 100 req/month free quota with conservative 2 req/min limit & >=120s cache
        if not global_rate_limiter.allow(self.provider_id, 2):
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                error="Metals.Dev conservative rate limit (2 req/min) reached.",
            )

        t0 = time.perf_counter()
        params = {"api_key": api_key, "currency": "USD", "unit": "toz"}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:

                async def _call() -> httpx.Response:
                    return await client.get(self.base_url, params=params)

                resp = await retry_async(_call, retries=2)
                if resp.status_code in (401, 403):
                    return ProviderResult(
                        provider_id=self.provider_id,
                        symbol="XAUUSD",
                        instrument_type="SPOT",
                        status=QualityStatus.OFFLINE,
                        latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                        error=f"Metals.Dev authentication failed ({resp.status_code}). Check METALS_DEV_API_KEY.",
                    )
                resp.raise_for_status()
                payload: dict[str, Any] = resp.json()
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                error=f"Metals.Dev request failed: {type(exc).__name__}",
            )

        latency = round((time.perf_counter() - t0) * 1000, 1)
        if payload.get("status") == "failure" or payload.get("success") is False:
            err_msg = str(payload.get("error_message") or payload.get("message") or "Metals.Dev returned failure status")
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.OFFLINE,
                latency_ms=latency,
                error=err_msg[:240],
            )

        metals_block = payload.get("metals") or {}
        gold_raw = metals_block.get("gold") if isinstance(metals_block, dict) else None
        if gold_raw is None:
            rates_block = payload.get("rates") or {}
            if isinstance(rates_block, dict) and rates_block.get("XAU"):
                xau_r = float(rates_block["XAU"])
                gold_raw = (1.0 / xau_r) if 0 < xau_r < 1.0 else xau_r

        try:
            price = float(gold_raw) if gold_raw is not None else 0.0
        except (TypeError, ValueError):
            price = 0.0

        if price <= 0:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol="XAUUSD",
                instrument_type="SPOT",
                status=QualityStatus.UNVERIFIED,
                latency_ms=latency,
                error="Missing or invalid gold price in Metals.Dev response.",
            )

        ts_utc = self._parse_metals_timestamp(payload)
        status = classify_freshness(ts_utc, source_verified=ts_utc is not None)
        res = ProviderResult(
            provider_id=self.provider_id,
            symbol="XAUUSD",
            instrument_type="SPOT",
            status=status,
            timestamp_utc=ts_utc,
            latency_ms=latency,
            data={
                "symbol": "XAUUSD",
                "instrument_type": "SPOT",
                "price": round(price, 3),
                "price_type": "SPOT_METALS_DEV",
                "currency": str(payload.get("currency", "USD")),
                "unit": str(payload.get("unit", "toz")),
                "timezone": "UTC",
            },
            limitations=["Free Metals.Dev plan (100 req/month): spot snapshot only (intraday candles require MT5 local bridge)."],
        )
        global_cache.set(cache_key, res, ttl_sec=max(settings.cache_ttl_sec, 120))
        return res

    @staticmethod
    def _parse_metals_timestamp(payload: dict[str, Any]) -> datetime | None:
        ts_block = payload.get("timestamps")
        raw: Any = None
        if isinstance(ts_block, dict):
            raw = ts_block.get("metal") or ts_block.get("currency")
        if raw is None:
            raw = payload.get("timestamp")
        if raw is None:
            return None
        if isinstance(raw, (int, float)):
            return datetime.fromtimestamp(float(raw), tz=timezone.utc)
        if isinstance(raw, str):
            try:
                dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
                return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
            except ValueError:
                return None
        return None
