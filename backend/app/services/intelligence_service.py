"""Intelligence Orchestrator: Macro sync, News sync, Technical, Quant, Regime, Signals & Backtests."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database.models import (
    AnalysisResult,
    BacktestResult,
    MacroSeries,
    NewsArticle,
    SignalHistory,
    StrategyConfig,
)
from backend.app.engines.backtest_engine import run_backtest_research
from backend.app.engines.fundamental_engine import analyze_fundamentals
from backend.app.engines.quant_engine import analyze_quantitative
from backend.app.engines.regime_engine import detect_market_regime
from backend.app.engines.signal_engine import generate_signal_decision
from backend.app.engines.technical_engine import analyze_technical
from backend.app.providers.fred_macro import FRED_SERIES_META, FredMacroAdapter
from backend.app.providers.rss_news import RssNewsAdapter
from backend.app.services.audit_service import record_provider_health
from backend.app.services.data_quality import QualityStatus
from backend.app.services.market_service import get_all_key_quotes, get_instrument_candles

fred_adapter = FredMacroAdapter()
rss_adapter = RssNewsAdapter()

KEY_MACRO_IDS = (
    "CPIAUCSL",
    "CPILFESL",
    "PCEPI",
    "PCEPILFE",
    "FEDFUNDS",
    "DGS10",
    "DFII10",
    "UNRATE",
    "PAYEMS",
    "T10YIE",
)


async def sync_and_get_macro_data(db: Session, *, refresh: bool = True, limit: int = 120) -> dict[str, Any]:
    """Fetch & persist authentic FRED observations for all 10 required US macro series."""
    series_map: dict[str, list[dict[str, Any]]] = {}
    statuses: dict[str, str] = {}
    limitations: list[str] = []

    if refresh:
        results = await asyncio.gather(
            *(fred_adapter.fetch_series(sid, limit=limit) for sid in KEY_MACRO_IDS),
            return_exceptions=False,
        )
        for sid, res in zip(KEY_MACRO_IDS, results):
            statuses[sid] = res.status.value
            if res.limitations:
                limitations.extend(res.limitations)
            obs = res.data.get("observations") or []
            if obs:
                record_provider_health(db, "fred", res.status.value, latency_ms=res.latency_ms, increment_usage=True)
                existing = {
                    r[0]
                    for r in db.query(MacroSeries.observation_date).filter_by(series_id=sid).all()
                }
                for idx, item in enumerate(obs):
                    od = item["observation_date"]
                    if od in existing:
                        continue
                    prev_v = obs[idx - 1]["value"] if idx > 0 else None
                    db.add(
                        MacroSeries(
                            series_id=sid,
                            title=FRED_SERIES_META[sid]["title"],
                            provider_id="fred",
                            observation_date=od,
                            release_date=item.get("release_date"),
                            value=float(item["value"]),
                            previous_value=prev_v,
                            frequency=FRED_SERIES_META[sid]["frequency"],
                            units=FRED_SERIES_META[sid]["units"],
                            data_quality_status=res.status.value,
                        )
                    )
                    existing.add(od)
                db.commit()
            elif res.error:
                record_provider_health(db, "fred", QualityStatus.OFFLINE.value, latency_ms=res.latency_ms, error=res.error)

    for sid in KEY_MACRO_IDS:
        rows = (
            db.query(MacroSeries)
            .filter_by(series_id=sid)
            .order_by(MacroSeries.observation_date.asc())
            .all()
        )
        rows = rows[-limit:]
        series_map[sid] = [
            {
                "series_id": r.series_id,
                "title": r.title,
                "observation_date": r.observation_date,
                "release_date": r.release_date,
                "value": r.value,
                "previous_value": r.previous_value,
                "frequency": r.frequency,
                "units": r.units,
                "data_quality_status": r.data_quality_status,
            }
            for r in rows
        ]
        if sid not in statuses:
            statuses[sid] = rows[-1].data_quality_status if rows else QualityStatus.OFFLINE.value

    return {
        "series": series_map,
        "statuses": statuses,
        "limitations": sorted(set(limitations)),
    }


async def sync_and_get_news(
    db: Session,
    *,
    refresh: bool = True,
    category: str | None = None,
    search: str | None = None,
    limit: int = 60,
) -> dict[str, Any]:
    """Aggregate public RSS articles with deduplication and zero headline fabrication."""
    errors: list[str] = []
    if refresh:
        res = await rss_adapter.fetch_all_feeds()
        record_provider_health(db, "rss_news", res.status.value, latency_ms=res.latency_ms, error=res.error)
        if res.error:
            errors.append(res.error)
        articles = res.data.get("articles") or []
        if articles:
            existing_hashes = {r[0] for r in db.query(NewsArticle.content_hash).all()}
            for art in articles:
                if art["content_hash"] in existing_hashes:
                    continue
                db.add(NewsArticle(**art))
                existing_hashes.add(art["content_hash"])
            db.commit()

    q = db.query(NewsArticle)
    if category and category != "ALL":
        q = q.filter(NewsArticle.category == category)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((NewsArticle.title.ilike(like)) | (NewsArticle.summary.ilike(like)))
    rows = q.order_by(NewsArticle.published_utc.desc()).limit(limit).all()

    return {
        "articles": [
            {
                "id": r.id,
                "title": r.title,
                "publisher": r.publisher,
                "url": r.url,
                "category": r.category,
                "related_instruments": r.related_instruments,
                "summary": r.summary,
                "sentiment_label": r.sentiment_label,
                "sentiment_source": r.sentiment_source,
                "published_utc": (
                    r.published_utc.replace(tzinfo=timezone.utc) if r.published_utc.tzinfo is None else r.published_utc
                ).isoformat(),
            }
            for r in rows
        ],
        "errors": errors,
        "disclaimer": "Headlines come strictly from verified public RSS feeds; sentiment cues are NOT confirmed market impact.",
    }


async def run_full_intelligence_pipeline(
    db: Session,
    *,
    symbol: str = "GC",
    timeframe: str = "D1",
    refresh: bool = True,
) -> dict[str, Any]:
    """Execute Technical, Quantitative, Fundamental, Regime, and Signal engines end-to-end."""
    settings = get_settings()
    quotes = await get_all_key_quotes(db, refresh=refresh)
    gold_pack = await get_instrument_candles(db, symbol=symbol, timeframe=timeframe, limit=300, refresh=refresh)
    dxy_pack = await get_instrument_candles(db, symbol="DXY", timeframe=timeframe if timeframe in ("H1", "D1", "W1") else "D1", limit=300, refresh=refresh)
    us10y_pack = await get_instrument_candles(db, symbol="US10Y", timeframe=timeframe if timeframe in ("H1", "D1", "W1") else "D1", limit=300, refresh=refresh)

    macro_pack = await sync_and_get_macro_data(db, refresh=refresh, limit=120)
    geo_count = db.query(NewsArticle).filter(NewsArticle.category == "Geopolitics").count()

    fundamental = analyze_fundamentals(
        macro_map=macro_pack["series"],
        dxy_quote=quotes.get("DXY"),
        us10y_quote=quotes.get("US10Y"),
        geopolitical_news_count=geo_count,
    )
    technical = analyze_technical(gold_pack.get("candles") or [])
    quant = analyze_quantitative(
        gold_pack.get("candles") or [],
        dxy_candles=dxy_pack.get("candles"),
        us10y_candles=us10y_pack.get("candles"),
    )
    regime = detect_market_regime(technical, quant)
    signal = generate_signal_decision(
        symbol=symbol,
        timeframe=timeframe,
        data_quality=str(gold_pack.get("data_quality_status", QualityStatus.UNVERIFIED.value)),
        fundamental=fundamental,
        technical=technical,
        quant=quant,
        regime=regime,
        min_confidence=0.55,
    )

    # Persist latest analysis & signal auditability cleanly
    for eng_name, res_obj, cls_key in (
        ("FUNDAMENTAL", fundamental, "fundamental_bias"),
        ("TECHNICAL", technical, "technical_bias"),
        ("QUANT", quant, "quant_bias"),
        ("REGIME", regime, "primary_regime"),
    ):
        db.add(
            AnalysisResult(
                engine_name=eng_name,
                symbol=symbol,
                timeframe=timeframe,
                classification=str(res_obj.get(cls_key, "UNKNOWN")),
                raw_score=res_obj.get("raw_score") or res_obj.get("technical_score") or res_obj.get("quant_score"),
                normalized_score=res_obj.get("normalized_score") or res_obj.get("technical_score") or res_obj.get("quant_score"),
                confidence=res_obj.get("confidence"),
                data_quality_status=str(gold_pack.get("data_quality_status", "UNVERIFIED")),
                payload_json=json.dumps(res_obj, default=str),
            )
        )

    bar_ts_raw = signal.get("confirmed_bar_timestamp_utc")
    bar_ts = None
    if isinstance(bar_ts_raw, datetime):
        bar_ts = bar_ts_raw
    elif isinstance(bar_ts_raw, str):
        try:
            bar_ts = datetime.fromisoformat(bar_ts_raw.replace("Z", "+00:00"))
        except ValueError:
            bar_ts = None

    scen = signal.get("scenario") or {}
    db.add(
        SignalHistory(
            symbol=symbol,
            timeframe=timeframe,
            bar_timestamp_utc=bar_ts,
            signal_output=signal["signal_output"],
            directional_bias=signal["directional_bias"],
            setup_status=signal["setup_status"],
            fundamental_score=signal["scores"]["fundamental"],
            technical_score=signal["scores"]["technical"],
            quant_score=signal["scores"]["quantitative"],
            total_score=signal["scores"]["weighted_total"],
            confidence=signal["confidence"],
            entry_price=scen.get("entry"),
            stop_loss=scen.get("stop_loss"),
            take_profit=scen.get("take_profit"),
            risk_reward=scen.get("risk_reward"),
            data_quality_status=signal["data_quality"],
            rationale_json=json.dumps(signal, default=str),
        )
    )
    db.commit()

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "display_timezone": settings.display_timezone,
        "quotes": quotes,
        "candles_meta": {
            "provider_id": gold_pack.get("provider_id"),
            "instrument_type": gold_pack.get("instrument_type"),
            "data_quality_status": gold_pack.get("data_quality_status"),
            "count": len(gold_pack.get("candles") or []),
            "limitations": gold_pack.get("limitations") or [],
        },
        "fundamental": fundamental,
        "technical": technical,
        "quant": quant,
        "regime": regime,
        "signal": signal,
    }


async def execute_and_save_backtest(db: Session, params: dict[str, Any]) -> dict[str, Any]:
    """Run historical + walk-forward simulation and persist configuration/result in SQLite."""
    symbol = str(params.get("symbol", "GC"))
    timeframe = str(params.get("timeframe", "D1"))
    candle_pack = await get_instrument_candles(db, symbol=symbol, timeframe=timeframe, limit=600, refresh=True)
    candles = candle_pack.get("candles") or []

    res = run_backtest_research(
        candles,
        symbol=symbol,
        timeframe=timeframe,
        strategy_name=str(params.get("strategy_name", "EMA Cross + ATR Risk Model")),
        fast_ema=int(params.get("fast_ema", 20)),
        slow_ema=int(params.get("slow_ema", 50)),
        atr_sl_mult=float(params.get("atr_sl_mult", 1.5)),
        tp_rr=float(params.get("tp_rr", 2.0)),
        spread=float(params.get("spread", 0.30)),
        slippage=float(params.get("slippage", 0.10)),
        commission_per_trade=float(params.get("commission_per_trade", 0.0)),
        train_ratio=float(params.get("train_ratio", 0.70)),
        walk_forward_folds=int(params.get("walk_forward_folds", 3)),
    )

    if res.get("status") == "OK":
        full = res["full_sample"]
        cfg_name = res["strategy_name"]
        cfg = db.query(StrategyConfig).filter_by(name=cfg_name).first()
        if not cfg:
            cfg = StrategyConfig(name=cfg_name, symbol=symbol, timeframe=timeframe, params_json=json.dumps(params))
            db.add(cfg)
            db.flush()
        else:
            cfg.params_json = json.dumps(params)
            cfg.updated_at_utc = datetime.now(timezone.utc)

        db.add(
            BacktestResult(
                strategy_id=cfg.id,
                strategy_name=cfg_name,
                symbol=symbol,
                timeframe=timeframe,
                total_trades=full["total_trades"],
                win_rate=full["win_rate"],
                profit_factor=full["profit_factor"],
                max_drawdown_pct=full["max_drawdown_pct"],
                expectancy_r=full["expectancy_r"],
                avg_r_multiple=full["avg_r_multiple"],
                is_hypothetical=True,
                result_json=json.dumps(res, default=str),
            )
        )
        db.commit()

    return res
