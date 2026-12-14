"""Base provider contract enforcing rate limiting, timeouts, caching, and data quality metadata."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from backend.app.services.data_quality import QualityStatus


@dataclass
class ProviderResult:
    """Normalized envelope returned by every provider adapter."""

    provider_id: str
    symbol: str
    instrument_type: str
    status: QualityStatus
    timestamp_utc: datetime | None = None
    data: dict[str, Any] = field(default_factory=dict)
    candles: list[dict[str, Any]] = field(default_factory=list)
    latency_ms: float | None = None
    error: str = ""
    limitations: list[str] = field(default_factory=list)
