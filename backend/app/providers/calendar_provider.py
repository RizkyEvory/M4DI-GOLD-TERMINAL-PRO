"""Economic Calendar Provider Abstraction (Official FOMC schedule, CSV import, manual events)."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.database.models import EconomicEvent


# Published official Federal Reserve FOMC meeting dates (zero fabricated forecasts/actuals)
OFFICIAL_FOMC_DATES_UTC: list[tuple[str, str]] = [
    ("FOMC Interest Rate Decision & Statement", "2026-12-16T19:00:00Z"),
    ("FOMC Interest Rate Decision & Statement", "2027-01-27T19:00:00Z"),
    ("FOMC Interest Rate Decision & Statement", "2027-03-17T18:00:00Z"),
    ("FOMC Interest Rate Decision & Statement", "2027-04-28T18:00:00Z"),
    ("FOMC Interest Rate Decision & Statement", "2027-06-09T18:00:00Z"),
]


def parse_utc_iso(raw: str) -> datetime:
    dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def seed_official_fomc_schedule(db: Session) -> int:
    """Insert verified public FOMC schedule dates without inventing forecast values."""
    added = 0
    for name, iso_ts in OFFICIAL_FOMC_DATES_UTC:
        dt = parse_utc_iso(iso_ts)
        exists = (
            db.query(EconomicEvent)
            .filter_by(event_name=name, currency="USD", scheduled_utc=dt, source="Federal Reserve Official Schedule")
            .first()
        )
        if not exists:
            db.add(
                EconomicEvent(
                    event_name=name,
                    currency="USD",
                    country="United States",
                    scheduled_utc=dt,
                    impact_level="HIGH",
                    actual=None,
                    forecast=None,
                    previous=None,
                    revision=None,
                    source="Federal Reserve Official Schedule",
                )
            )
            added += 1
    if added:
        db.commit()
    return added


def import_events_from_csv(db: Session, csv_text: str, default_source: str = "csv_import") -> tuple[int, list[str]]:
    """Parse validated CSV economic calendar records without fabricating missing fields."""
    reader = csv.DictReader(io.StringIO(csv_text))
    inserted = 0
    errors: list[str] = []

    for idx, row in enumerate(reader, start=1):
        name = (row.get("event_name") or "").strip()
        ts_raw = (row.get("scheduled_utc") or "").strip()
        if not name or not ts_raw:
            errors.append(f"Row {idx}: missing event_name or scheduled_utc")
            continue
        try:
            dt = parse_utc_iso(ts_raw)
        except ValueError:
            errors.append(f"Row {idx}: invalid scheduled_utc '{ts_raw}'")
            continue

        currency = (row.get("currency") or "USD").strip().upper()[:16]
        country = (row.get("country") or "United States").strip()[:64]
        impact = (row.get("impact_level") or "MEDIUM").strip().upper()
        if impact not in ("HIGH", "MEDIUM", "LOW"):
            impact = "MEDIUM"
        src = (row.get("source") or default_source).strip()[:64]

        exists = (
            db.query(EconomicEvent)
            .filter_by(event_name=name, currency=currency, scheduled_utc=dt, source=src)
            .first()
        )
        if exists:
            exists.actual = (row.get("actual") or "").strip() or exists.actual
            exists.forecast = (row.get("forecast") or "").strip() or exists.forecast
            exists.previous = (row.get("previous") or "").strip() or exists.previous
            exists.revision = (row.get("revision") or "").strip() or exists.revision
            continue

        db.add(
            EconomicEvent(
                event_name=name[:200],
                currency=currency,
                country=country,
                scheduled_utc=dt,
                impact_level=impact,
                actual=(row.get("actual") or "").strip() or None,
                forecast=(row.get("forecast") or "").strip() or None,
                previous=(row.get("previous") or "").strip() or None,
                revision=(row.get("revision") or "").strip() or None,
                source=src,
            )
        )
        inserted += 1

    db.commit()
    return inserted, errors


def create_manual_event(db: Session, payload: dict[str, Any]) -> EconomicEvent:
    dt = parse_utc_iso(str(payload["scheduled_utc"]))
    impact = str(payload.get("impact_level", "MEDIUM")).upper()
    if impact not in ("HIGH", "MEDIUM", "LOW"):
        impact = "MEDIUM"
    name = str(payload["event_name"]).strip()[:200]
    currency = str(payload.get("currency", "USD")).strip().upper()[:16]
    src = str(payload.get("source", "manual_entry")).strip()[:64]

    existing = (
        db.query(EconomicEvent)
        .filter_by(event_name=name, currency=currency, scheduled_utc=dt, source=src)
        .first()
    )
    if existing:
        existing.impact_level = impact
        existing.actual = payload.get("actual") or existing.actual
        existing.forecast = payload.get("forecast") or existing.forecast
        existing.previous = payload.get("previous") or existing.previous
        existing.revision = payload.get("revision") or existing.revision
        db.commit()
        db.refresh(existing)
        return existing

    evt = EconomicEvent(
        event_name=name,
        currency=currency,
        country=str(payload.get("country", "United States")).strip()[:64],
        scheduled_utc=dt,
        impact_level=impact,
        actual=payload.get("actual") or None,
        forecast=payload.get("forecast") or None,
        previous=payload.get("previous") or None,
        revision=payload.get("revision") or None,
        source=src,
    )
    db.add(evt)
    db.commit()
    db.refresh(evt)
    return evt
