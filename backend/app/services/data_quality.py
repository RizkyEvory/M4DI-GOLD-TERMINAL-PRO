"""Mandatory Data Quality Engine: freshness classification, rate limiting, retries, and caching."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Awaitable, Callable, TypeVar

import httpx

from backend.app.config import get_settings


class QualityStatus(str, Enum):
    LIVE = "LIVE"
    DELAYED = "DELAYED"
    STALE = "STALE"
    OFFLINE = "OFFLINE"
    UNVERIFIED = "UNVERIFIED"


T = TypeVar("T")


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive or aware datetime to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def classify_freshness(
    timestamp_utc: datetime | None,
    *,
    is_intentionally_delayed: bool = False,
    source_verified: bool = True,
    live_threshold_sec: int | None = None,
    delayed_threshold_sec: int | None = None,
    now_utc: datetime | None = None,
) -> QualityStatus:
    """Classify market or macro data point strictly without hiding stale records."""
    if not source_verified or timestamp_utc is None:
        return QualityStatus.UNVERIFIED

    settings = get_settings()
    live_max = live_threshold_sec or settings.quote_live_max_age_sec
    delayed_max = delayed_threshold_sec or settings.quote_delayed_max_age_sec

    ts = ensure_utc(timestamp_utc)
    now = ensure_utc(now_utc) or datetime.now(timezone.utc)
    assert ts is not None
    age_sec = (now - ts).total_seconds()

    # Future timestamps beyond small clock skew (> 60s) are untrusted
    if age_sec < -60:
        return QualityStatus.UNVERIFIED

    if is_intentionally_delayed:
        return QualityStatus.DELAYED if age_sec <= delayed_max else QualityStatus.STALE

    if age_sec <= live_max:
        return QualityStatus.LIVE
    if age_sec <= delayed_max:
        return QualityStatus.DELAYED
    return QualityStatus.STALE


def validate_ohlcv_bar(open_: float, high: float, low: float, close: float) -> bool:
    """Verify OHLC invariants and reject corrupted or non-positive bars."""
    vals = (open_, high, low, close)
    if any(v is None or v <= 0 for v in vals):
        return False
    if high < max(open_, close) or low > min(open_, close) or high < low:
        return False
    return True


@dataclass
class _CacheItem:
    value: object
    expires_at: float


class InMemoryCache:
    """Lightweight TTL cache suitable for 8 GB RAM Windows hardware."""

    def __init__(self, max_items: int = 512) -> None:
        self._store: dict[str, _CacheItem] = {}
        self._max_items = max_items

    def get(self, key: str) -> object | None:
        item = self._store.get(key)
        if not item:
            return None
        if time.monotonic() > item.expires_at:
            self._store.pop(key, None)
            return None
        return item.value

    def set(self, key: str, value: object, ttl_sec: int = 60) -> None:
        if len(self._store) >= self._max_items:
            oldest_key = next(iter(self._store))
            self._store.pop(oldest_key, None)
        self._store[key] = _CacheItem(value=value, expires_at=time.monotonic() + ttl_sec)

    def clear(self) -> int:
        count = len(self._store)
        self._store.clear()
        return count


class ProviderRateLimiter:
    """Sliding 60-second window rate limiter per provider."""

    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = {}

    def allow(self, provider_id: str, limit_per_min: int) -> bool:
        now = time.monotonic()
        bucket = [ts for ts in self._hits.get(provider_id, []) if now - ts < 60.0]
        if len(bucket) >= max(1, limit_per_min):
            self._hits[provider_id] = bucket
            return False
        bucket.append(now)
        self._hits[provider_id] = bucket
        return True


async def retry_async(
    fn: Callable[[], Awaitable[T]],
    *,
    retries: int = 3,
    base_delay: float = 0.4,
    timeout_exceptions: tuple[type[BaseException], ...] = (httpx.TimeoutException, httpx.TransportError),
) -> T:
    """Execute async network call with bounded exponential backoff."""
    last_exc: BaseException | None = None
    for attempt in range(retries):
        try:
            return await fn()
        except timeout_exceptions as exc:
            last_exc = exc
            if attempt < retries - 1:
                await asyncio.sleep(base_delay * (2**attempt))
    assert last_exc is not None
    raise last_exc


global_cache = InMemoryCache()
global_rate_limiter = ProviderRateLimiter()
