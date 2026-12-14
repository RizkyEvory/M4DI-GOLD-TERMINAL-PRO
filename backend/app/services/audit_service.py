"""Structured audit & provider health logging without exposing API credentials."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from backend.app.database.models import AuditLog, ProviderStatus


def write_audit_log(
    db: Session,
    component: str,
    action: str,
    message: str,
    *,
    severity: str = "INFO",
    metadata: dict | None = None,
) -> None:
    """Persist an operational audit record."""
    entry = AuditLog(
        component=component,
        action=action,
        severity=severity,
        message=message[:1000],
        metadata_json=json.dumps(metadata or {}, default=str),
    )
    db.add(entry)
    db.commit()


def record_provider_health(
    db: Session,
    provider_id: str,
    status: str,
    *,
    latency_ms: float | None = None,
    error: str = "",
    increment_usage: bool = True,
) -> None:
    """Record latest health telemetry for a registered provider."""
    last = (
        db.query(ProviderStatus)
        .filter(ProviderStatus.provider_id == provider_id)
        .order_by(ProviderStatus.id.desc())
        .first()
    )
    prev_count = last.requests_today if last else 0
    now = datetime.now(timezone.utc)
    rec = ProviderStatus(
        provider_id=provider_id,
        status=status,
        latency_ms=latency_ms,
        requests_today=prev_count + (1 if increment_usage else 0),
        last_error=error[:500],
        last_success_utc=now if status in ("LIVE", "DELAYED") else (last.last_success_utc if last else None),
        checked_at_utc=now,
    )
    db.add(rec)
    db.commit()
