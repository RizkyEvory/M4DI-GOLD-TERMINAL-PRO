"""Pytest suite covering Financial Engines, Signal Safeguards, Backtesting Zero Look-Ahead, and FastAPI Routes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

from backend.app.engines.backtest_engine import run_backtest_research
from backend.app.engines.quant_engine import analyze_quantitative, compute_synchronized_correlation
from backend.app.engines.regime_engine import detect_market_regime
from backend.app.engines.signal_engine import generate_signal_decision
from backend.app.engines.technical_engine import analyze_technical
from backend.app.main import app
from backend.app.providers.rss_news import RssNewsAdapter
from backend.app.services.data_quality import QualityStatus, classify_freshness


def _synthetic_ohlcv(n: int = 120, start_px: float = 2500.0, drift: float = 1.8) -> list[dict]:
    base = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    bars = []
    px = start_px
    for i in range(n):
        wave = float(np.sin(i / 4.0) * 8.0)
        o = px
        c = max(100.0, px + drift + wave * 0.25)
        h = max(o, c) + 6.0
        l = min(o, c) - 6.0
        bars.append(
            {
                "timestamp_utc": base + timedelta(days=i),
                "open": round(o, 2),
                "high": round(h, 2),
                "low": round(l, 2),
                "close": round(c, 2),
                "volume": 1000.0 + i * 5.0,
                "is_closed": True,
            }
        )
        px = c
    return bars


def test_11_sqlite_unavailable_reported_cleanly():
    client = TestClient(app)
    with patch("backend.app.main.SessionLocal", side_effect=RuntimeError("DB locked")):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["database_ok"] is False
        assert r.json()["status"] == "DEGRADED"


def test_12_api_cors_restricts_untrusted_origin():
    client = TestClient(app)
    r = client.get("/api/health", headers={"Origin": "https://evil-attacker.example"})
    assert r.status_code == 200
    assert "access-control-allow-origin" not in r.headers


def test_13_historical_candle_gaps_synchronized_correlation():
    bars_a = _synthetic_ohlcv(40)
    # Remove half the bars from bars_b to simulate gaps
    bars_b = [b for idx, b in enumerate(bars_a) if idx % 2 == 0]
    corr = compute_synchronized_correlation(bars_a, bars_b)
    assert corr["available"] is True
    assert corr["sample_size"] == 19  # only overlapping closed timestamps used


def test_14_invalid_timestamps_rejected():
    now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
    future_ts = now + timedelta(hours=2)
    assert classify_freshness(future_ts, now_utc=now) == QualityStatus.UNVERIFIED
    assert classify_freshness(None, now_utc=now) == QualityStatus.UNVERIFIED

    xml = """<?xml version="1.0"?><rss version="2.0"><channel>
      <item><title>Missing date article</title><link>https://example.com/1</link></item>
    </channel></rss>"""
    assert RssNewsAdapter._parse_xml_feed(xml, "Test", "Gold", 10) == []


def test_15_signal_blocks_stale_and_incomplete_inputs():
    bars = _synthetic_ohlcv(80)
    tech = analyze_technical(bars)
    quant = analyze_quantitative(bars)
    regime = detect_market_regime(tech, quant)
    fund = {"status": "OK", "normalized_score": 45.0, "confidence": 0.75, "supporting_evidence": ["DXY down"], "conflicting_evidence": [], "missing_data": []}

    # Rule 1: Stale price blocks signal
    stale_sig = generate_signal_decision(
        symbol="GC",
        timeframe="D1",
        data_quality="STALE",
        fundamental=fund,
        technical=tech,
        quant=quant,
        regime=regime,
    )
    assert stale_sig["signal_output"] == "NO_SIGNAL"

    # Rule 2: Incomplete technical bars blocks signal
    bad_tech = analyze_technical(bars[:10])
    inc_sig = generate_signal_decision(
        symbol="GC",
        timeframe="D1",
        data_quality="DELAYED",
        fundamental=fund,
        technical=bad_tech,
        quant=quant,
        regime=regime,
    )
    assert inc_sig["signal_output"] == "NO_SIGNAL"

    # Valid signal separates bias vs setup cleanly
    valid_sig = generate_signal_decision(
        symbol="GC",
        timeframe="D1",
        data_quality="DELAYED",
        fundamental=fund,
        technical=tech,
        quant=quant,
        regime=regime,
        min_confidence=0.45,
    )
    assert valid_sig["signal_output"] in ("BULLISH", "BEARISH", "NEUTRAL")
    assert "directional_bias" in valid_sig and "setup_status" in valid_sig


def test_16_technical_excludes_provisional_intrabar_and_backtest_is_hypothetical():
    bars = _synthetic_ohlcv(120)
    bars[-1]["is_closed"] = False
    bars[-1]["close"] = 9999.0  # Extreme unclosed spike must NOT leak into confirmed calculation
    tech = analyze_technical(bars)
    assert tech["status"] == "OK"
    assert tech["last_close"] != 9999.0
    assert tech["provisional_intrabar"] is not None

    bt = run_backtest_research(bars, symbol="GC", timeframe="D1", fast_ema=10, slow_ema=25)
    assert bt["status"] == "OK"
    assert bt["is_hypothetical"] is True
    assert "walk_forward" in bt and "out_of_sample" in bt
