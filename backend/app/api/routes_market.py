"""Market Data API endpoints (XAUUSD Spot, COMEX Futures GC, GLD, DXY, US10Y, CSV import, MT5 status)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.database.models import MarketSymbol
from backend.app.database.session import get_db
from backend.app.schemas.terminal import CandleCsvImportIn
from backend.app.services.audit_service import write_audit_log
from backend.app.services.market_service import (
    get_all_key_quotes,
    get_instrument_candles,
    import_candles_csv,
    mt5_adapter,
)

router = APIRouter(prefix="/api/market", tags=["Market Data"])


@router.get("/symbols")
def list_symbols(db: Session = Depends(get_db)) -> dict:
    rows = db.query(MarketSymbol).filter_by(is_active=True).order_by(MarketSymbol.id.asc()).all()
    return {
        "symbols": [
            {
                "symbol": r.symbol,
                "display_name": r.display_name,
                "instrument_type": r.instrument_type,
                "currency": r.currency,
                "exchange": r.exchange,
                "description": r.description,
            }
            for r in rows
        ]
    }


@router.get("/quotes")
async def fetch_quotes(
    refresh: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> dict:
    quotes = await get_all_key_quotes(db, refresh=refresh)
    return {"quotes": quotes}


@router.get("/candles")
async def fetch_candles(
    symbol: str = Query(default="GC"),
    timeframe: str = Query(default="D1"),
    limit: int = Query(default=250, ge=20, le=1000),
    refresh: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> dict:
    pack = await get_instrument_candles(db, symbol=symbol, timeframe=timeframe, limit=limit, refresh=refresh)
    # Serialize datetime objects cleanly
    serialized = []
    for c in pack.get("candles") or []:
        ts = c["timestamp_utc"]
        serialized.append({**c, "timestamp_utc": ts.isoformat() if hasattr(ts, "isoformat") else str(ts)})
    pack["candles"] = serialized
    return pack


@router.post("/import-csv")
def import_candles(payload: CandleCsvImportIn, db: Session = Depends(get_db)) -> dict:
    inserted, errors = import_candles_csv(
        db,
        symbol=payload.symbol,
        timeframe=payload.timeframe,
        csv_text=payload.csv_text,
        source_label=payload.source_label,
    )
    write_audit_log(
        db,
        "market_service",
        "csv_import",
        f"Imported {inserted} candles for {payload.symbol} ({payload.timeframe}).",
        metadata={"errors_count": len(errors)},
    )
    return {"inserted": inserted, "errors": errors[:20]}


@router.get("/mt5-status")
def check_mt5() -> dict:
    return mt5_adapter.check_connection()
