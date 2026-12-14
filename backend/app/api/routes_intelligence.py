"""Intelligence Engines API: Macro, News, Calendar, Technical, Quant, Regime, Signals, Backtest & Command Center."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.database.models import BacktestResult, EconomicEvent, SignalHistory
from backend.app.database.session import get_db
from backend.app.providers.calendar_provider import (
    create_manual_event,
    import_events_from_csv,
    seed_official_fomc_schedule,
)
from backend.app.schemas.terminal import BacktestRequest, CsvImportIn, ManualEventIn
from backend.app.services.audit_service import write_audit_log
from backend.app.services.intelligence_service import (
    execute_and_save_backtest,
    run_full_intelligence_pipeline,
    sync_and_get_macro_data,
    sync_and_get_news,
)

router = APIRouter(prefix="/api", tags=["Intelligence"])


@router.get("/command-center")
async def get_command_center(
    symbol: str = Query(default="GC"),
    timeframe: str = Query(default="D1"),
    refresh: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    intel = await run_full_intelligence_pipeline(db, symbol=symbol, timeframe=timeframe, refresh=refresh)
    news = await sync_and_get_news(db, refresh=refresh, limit=8)
    seed_official_fomc_schedule(db)
    now_utc = datetime.now(timezone.utc)
    upcoming = (
        db.query(EconomicEvent)
        .filter(EconomicEvent.scheduled_utc >= now_utc)
        .order_by(EconomicEvent.scheduled_utc.asc())
        .limit(8)
        .all()
    )
    return {
        **intel,
        "latest_news": news["articles"],
        "upcoming_events": [
            {
                "id": e.id,
                "event_name": e.event_name,
                "currency": e.currency,
                "country": e.country,
                "scheduled_utc": (
                    e.scheduled_utc.replace(tzinfo=timezone.utc) if e.scheduled_utc.tzinfo is None else e.scheduled_utc
                ).isoformat(),
                "impact_level": e.impact_level,
                "actual": e.actual,
                "forecast": e.forecast,
                "previous": e.previous,
                "source": e.source,
            }
            for e in upcoming
        ],
    }


@router.get("/macro")
async def get_macro(
    refresh: bool = Query(default=True),
    limit: int = Query(default=120, ge=10, le=500),
    db: Session = Depends(get_db),
) -> dict:
    return await sync_and_get_macro_data(db, refresh=refresh, limit=limit)


@router.get("/news")
async def get_news(
    refresh: bool = Query(default=True),
    category: str = Query(default="ALL"),
    search: str = Query(default=""),
    limit: int = Query(default=50, ge=5, le=200),
    db: Session = Depends(get_db),
) -> dict:
    return await sync_and_get_news(db, refresh=refresh, category=category, search=search, limit=limit)


@router.get("/calendar")
def get_calendar(
    impact: str = Query(default="ALL"),
    currency: str = Query(default="ALL"),
    db: Session = Depends(get_db),
) -> dict:
    seed_official_fomc_schedule(db)
    q = db.query(EconomicEvent)
    if impact != "ALL":
        q = q.filter(EconomicEvent.impact_level == impact.upper())
    if currency != "ALL":
        q = q.filter(EconomicEvent.currency == currency.upper())
    rows = q.order_by(EconomicEvent.scheduled_utc.asc()).limit(200).all()
    return {
        "events": [
            {
                "id": r.id,
                "event_name": r.event_name,
                "currency": r.currency,
                "country": r.country,
                "scheduled_utc": (
                    r.scheduled_utc.replace(tzinfo=timezone.utc) if r.scheduled_utc.tzinfo is None else r.scheduled_utc
                ).isoformat(),
                "impact_level": r.impact_level,
                "actual": r.actual,
                "forecast": r.forecast,
                "previous": r.previous,
                "revision": r.revision,
                "source": r.source,
            }
            for r in rows
        ]
    }


@router.post("/calendar/events")
def add_calendar_event(payload: ManualEventIn, db: Session = Depends(get_db)) -> dict:
    evt = create_manual_event(db, payload.model_dump())
    write_audit_log(db, "calendar", "manual_event", f"Added event '{evt.event_name}'")
    return {"id": evt.id, "event_name": evt.event_name}


@router.post("/calendar/import-csv")
def import_calendar_csv(payload: CsvImportIn, db: Session = Depends(get_db)) -> dict:
    inserted, errors = import_events_from_csv(db, payload.csv_text)
    write_audit_log(db, "calendar", "csv_import", f"Imported {inserted} economic events.")
    return {"inserted": inserted, "errors": errors[:20]}


@router.get("/signals/history")
def get_signal_history(limit: int = Query(default=30, ge=1, le=200), db: Session = Depends(get_db)) -> dict:
    rows = db.query(SignalHistory).order_by(SignalHistory.id.desc()).limit(limit).all()
    return {
        "signals": [
            {
                "id": r.id,
                "symbol": r.symbol,
                "timeframe": r.timeframe,
                "signal_output": r.signal_output,
                "directional_bias": r.directional_bias,
                "setup_status": r.setup_status,
                "total_score": r.total_score,
                "confidence": r.confidence,
                "entry_price": r.entry_price,
                "stop_loss": r.stop_loss,
                "take_profit": r.take_profit,
                "risk_reward": r.risk_reward,
                "data_quality_status": r.data_quality_status,
                "created_at_utc": r.created_at_utc.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/backtest/run")
async def run_backtest(payload: BacktestRequest, db: Session = Depends(get_db)) -> dict:
    return await execute_and_save_backtest(db, payload.model_dump())


@router.get("/backtest/history")
def backtest_history(limit: int = Query(default=15, ge=1, le=100), db: Session = Depends(get_db)) -> dict:
    rows = db.query(BacktestResult).order_by(BacktestResult.id.desc()).limit(limit).all()
    return {
        "results": [
            {
                "id": r.id,
                "strategy_name": r.strategy_name,
                "symbol": r.symbol,
                "timeframe": r.timeframe,
                "total_trades": r.total_trades,
                "win_rate": r.win_rate,
                "profit_factor": r.profit_factor,
                "max_drawdown_pct": r.max_drawdown_pct,
                "expectancy_r": r.expectancy_r,
                "is_hypothetical": r.is_hypothetical,
                "created_at_utc": r.created_at_utc.isoformat(),
                "details": json.loads(r.result_json) if r.result_json else {},
            }
            for r in rows
        ]
    }
