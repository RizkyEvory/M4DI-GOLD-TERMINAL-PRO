"""Official FRED API Adapter + Free Public FRED CSV Fallback (never invents forecast values)."""

from __future__ import annotations

import csv
import io
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from backend.app.config import get_settings
from backend.app.providers.base import ProviderResult
from backend.app.services.data_quality import QualityStatus, global_cache, global_rate_limiter, retry_async

FRED_SERIES_META: dict[str, dict[str, str]] = {
    "CPIAUCSL": {"title": "Consumer Price Index (Headline CPI)", "frequency": "Monthly", "units": "Index 1982-1984=100"},
    "CPILFESL": {"title": "Core CPI (Less Food & Energy)", "frequency": "Monthly", "units": "Index 1982-1984=100"},
    "PCEPI": {"title": "PCE Price Index", "frequency": "Monthly", "units": "Index 2017=100"},
    "PCEPILFE": {"title": "Core PCE Price Index", "frequency": "Monthly", "units": "Index 2017=100"},
    "FEDFUNDS": {"title": "Effective Federal Funds Rate", "frequency": "Monthly", "units": "Percent"},
    "DGS10": {"title": "10-Year Treasury Nominal Yield", "frequency": "Daily", "units": "Percent"},
    "DFII10": {"title": "10-Year TIPS Real Yield", "frequency": "Daily", "units": "Percent"},
    "UNRATE": {"title": "US Unemployment Rate", "frequency": "Monthly", "units": "Percent"},
    "PAYEMS": {"title": "Nonfarm Payrolls (All Employees)", "frequency": "Monthly", "units": "Thousands of Persons"},
    "T10YIE": {"title": "10-Year Breakeven Inflation Rate", "frequency": "Daily", "units": "Percent"},
}


class FredMacroAdapter:
    """Retrieves authentic US macroeconomic time series from St. Louis Fed (FRED)."""

    provider_id = "fred"
    api_url = "https://api.stlouisfed.org/fred/series/observations"
    csv_url = "https://fred.stlouisfed.org/graph/fredgraph.csv"

    async def fetch_series(self, series_id: str, limit: int = 120) -> ProviderResult:
        meta = FRED_SERIES_META.get(series_id)
        if not meta:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=series_id,
                instrument_type="MACRO",
                status=QualityStatus.OFFLINE,
                error=f"Unsupported FRED series: {series_id}",
            )

        cache_key = f"fred:{series_id}:{limit}"
        cached = global_cache.get(cache_key)
        if isinstance(cached, ProviderResult):
            return cached

        if not global_rate_limiter.allow(self.provider_id, 60):
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=series_id,
                instrument_type="MACRO",
                status=QualityStatus.OFFLINE,
                error="FRED rate limit reached.",
            )

        settings = get_settings()
        if settings.fred_api_key.strip():
            res = await self._fetch_official_api(series_id, meta, settings.fred_api_key.strip(), limit)
        else:
            res = await self._fetch_public_csv(series_id, meta, limit)

        if res.status in (QualityStatus.LIVE, QualityStatus.DELAYED):
            global_cache.set(cache_key, res, ttl_sec=600)
        return res

    async def _fetch_official_api(
        self, series_id: str, meta: dict[str, str], api_key: str, limit: int
    ) -> ProviderResult:
        t0 = time.perf_counter()
        params = {
            "series_id": series_id,
            "api_key": api_key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": str(limit),
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:

                async def _call() -> httpx.Response:
                    return await client.get(self.api_url, params=params)

                resp = await retry_async(_call, retries=2)
                resp.raise_for_status()
                payload: dict[str, Any] = resp.json()
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=series_id,
                instrument_type="MACRO",
                status=QualityStatus.OFFLINE,
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                error=f"FRED API request failed: {type(exc).__name__}",
            )

        obs_list = payload.get("observations") or []
        records: list[dict[str, Any]] = []
        for row in reversed(obs_list):
            val_str = str(row.get("value", "")).strip()
            if not val_str or val_str == ".":
                continue
            try:
                val = float(val_str)
            except ValueError:
                continue
            records.append(
                {
                    "observation_date": str(row["date"]),
                    "release_date": str(row.get("realtime_start") or "") or None,
                    "value": val,
                }
            )

        return ProviderResult(
            provider_id=self.provider_id,
            symbol=series_id,
            instrument_type="MACRO",
            status=QualityStatus.LIVE if records else QualityStatus.UNVERIFIED,
            timestamp_utc=datetime.now(timezone.utc),
            latency_ms=round((time.perf_counter() - t0) * 1000, 1),
            data={
                "series_id": series_id,
                "title": meta["title"],
                "frequency": meta["frequency"],
                "units": meta["units"],
                "source": "FRED Official JSON API",
                "observations": records,
            },
        )

    async def _fetch_public_csv(self, series_id: str, meta: dict[str, str], limit: int) -> ProviderResult:
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:

                async def _call() -> httpx.Response:
                    return await client.get(self.csv_url, params={"id": series_id})

                resp = await retry_async(_call, retries=2)
                resp.raise_for_status()
                text = resp.text
        except Exception as exc:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=series_id,
                instrument_type="MACRO",
                status=QualityStatus.OFFLINE,
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                error=f"FRED public CSV failed: {type(exc).__name__}",
            )

        records: list[dict[str, Any]] = []
        reader = csv.reader(io.StringIO(text))
        next(reader, None)  # header
        for row in reader:
            if len(row) < 2:
                continue
            obs_date, val_str = row[0].strip(), row[1].strip()
            if not val_str or val_str == ".":
                continue
            try:
                val = float(val_str)
            except ValueError:
                continue
            records.append({"observation_date": obs_date, "release_date": None, "value": val})

        records = records[-limit:]
        return ProviderResult(
            provider_id=self.provider_id,
            symbol=series_id,
            instrument_type="MACRO",
            status=QualityStatus.DELAYED if records else QualityStatus.UNVERIFIED,
            timestamp_utc=datetime.now(timezone.utc),
            latency_ms=round((time.perf_counter() - t0) * 1000, 1),
            data={
                "series_id": series_id,
                "title": meta["title"],
                "frequency": meta["frequency"],
                "units": meta["units"],
                "source": "FRED Public CSV (No API Key)",
                "observations": records,
            },
            limitations=["Release date metadata requires FRED_API_KEY; observation dates preserved accurately."],
        )
