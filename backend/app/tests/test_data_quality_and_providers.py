"""Pytest suite covering Data Quality, Providers, News Deduplication, AI Offline, and Error Resilience."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.ai.analyst_service import run_ai_analyst_chat
from backend.app.config import get_settings
from backend.app.database.models import NewsArticle
from backend.app.database.seed import seed_reference_data
from backend.app.database.session import Base
from backend.app.engines.fundamental_engine import analyze_fundamentals
from backend.app.providers.gold_spot import AlphaVantageGoldAdapter, MetalsDevGoldAdapter
from backend.app.providers.rss_news import RssNewsAdapter, compute_article_hash
from backend.app.services.data_quality import (
    ProviderRateLimiter,
    QualityStatus,
    classify_freshness,
    global_cache,
    validate_ohlcv_bar,
)


@pytest.fixture()
def test_db(tmp_path):
    db_file = tmp_path / "test_gold.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    Session = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    db = Session()
    seed_reference_data(db)
    yield db
    db.close()
    eng.dispose()


@pytest.mark.asyncio
async def test_1_missing_api_key_alpha_vantage():
    global_cache.clear()
    with patch.dict(os.environ, {"ALPHA_VANTAGE_API_KEY": ""}):
        get_settings.cache_clear()
        res = await AlphaVantageGoldAdapter().fetch_spot_quote()
        assert res.status == QualityStatus.OFFLINE
        assert "not configured" in res.error.lower()


@pytest.mark.asyncio
async def test_2_invalid_api_key_ai_provider(test_db):
    mock_resp = httpx.Response(status_code=401, json={"error": "invalid_api_key"}, request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions"))
    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-invalid-test"}):
        get_settings.cache_clear()
        with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=mock_resp)):
            out = await run_ai_analyst_chat(
                test_db,
                provider_id="openai",
                model_override=None,
                session_id=None,
                template="macro_summary",
                prompt="test",
                symbol="GC",
                timeframe="D1",
            )
            assert out["ok"] is False
            assert "401" in out["error"]


@pytest.mark.asyncio
async def test_3_api_timeout_handled_gracefully():
    global_cache.clear()
    with patch.dict(os.environ, {"ALPHA_VANTAGE_API_KEY": "demo-key"}):
        get_settings.cache_clear()
        with patch("httpx.AsyncClient.get", new=AsyncMock(side_effect=httpx.TimeoutException("Timed out"))):
            res = await AlphaVantageGoldAdapter().fetch_spot_quote()
            assert res.status == QualityStatus.OFFLINE
            assert "TimeoutException" in res.error


def test_4_rate_limiter_enforces_cap():
    rl = ProviderRateLimiter()
    assert rl.allow("alpha_vantage", 2) is True
    assert rl.allow("alpha_vantage", 2) is True
    assert rl.allow("alpha_vantage", 2) is False


@pytest.mark.asyncio
async def test_5_empty_provider_response():
    global_cache.clear()
    empty_resp = httpx.Response(status_code=200, json={}, request=httpx.Request("GET", "https://www.alphavantage.co/query"))
    with patch.dict(os.environ, {"ALPHA_VANTAGE_API_KEY": "demo-key"}):
        get_settings.cache_clear()
        with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=empty_resp)):
            res = await AlphaVantageGoldAdapter().fetch_spot_quote()
            assert res.status == QualityStatus.UNVERIFIED


def test_6_invalid_market_price_rejected():
    assert validate_ohlcv_bar(2650.0, 2660.0, 2645.0, 2655.0) is True
    assert validate_ohlcv_bar(0.0, 2660.0, 2645.0, 2655.0) is False
    assert validate_ohlcv_bar(2650.0, 2640.0, 2645.0, 2655.0) is False  # high < close
    assert validate_ohlcv_bar(-10.0, 10.0, -20.0, 5.0) is False


def test_7_stale_market_data_classification():
    now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
    fresh = now - timedelta(seconds=30)
    delayed = now - timedelta(seconds=300)
    stale = now - timedelta(seconds=3600)
    assert classify_freshness(fresh, now_utc=now) == QualityStatus.LIVE
    assert classify_freshness(delayed, now_utc=now) == QualityStatus.DELAYED
    assert classify_freshness(stale, now_utc=now) == QualityStatus.STALE


def test_8_missing_economic_data_handled():
    res = analyze_fundamentals(macro_map={}, dxy_quote=None, us10y_quote=None)
    assert res["status"] == "PARTIAL_DATA"
    assert res["fundamental_bias"] == "NEUTRAL"
    assert len(res["missing_data"]) >= 3


def test_9_duplicate_news_prevention(test_db):
    xml = """<?xml version="1.0"?>
    <rss version="2.0"><channel>
      <item><title>Fed holds rates steady</title><link>https://www.federalreserve.gov/a.htm</link><pubDate>Mon, 14 Dec 2026 10:00:00 GMT</pubDate></item>
      <item><title>Fed holds rates steady</title><link>https://www.federalreserve.gov/a.htm</link><pubDate>Mon, 14 Dec 2026 10:00:00 GMT</pubDate></item>
    </channel></rss>"""
    parsed = RssNewsAdapter._parse_xml_feed(xml, "Fed", "Federal Reserve", 10)
    assert len(parsed) == 2
    assert parsed[0]["content_hash"] == compute_article_hash("Fed holds rates steady", "https://www.federalreserve.gov/a.htm")
    # Insert once, deduplicate second
    seen = set()
    for a in parsed:
        if a["content_hash"] not in seen:
            seen.add(a["content_hash"])
            test_db.add(NewsArticle(**a))
    test_db.commit()
    assert test_db.query(NewsArticle).count() == 1


@pytest.mark.asyncio
async def test_10_ai_provider_offline_does_not_crash(test_db):
    with patch.dict(os.environ, {"DEEPSEEK_API_KEY": ""}):
        get_settings.cache_clear()
        out = await run_ai_analyst_chat(
            test_db,
            provider_id="deepseek",
            model_override=None,
            session_id=None,
            template="bull_vs_bear",
            prompt="",
            symbol="GC",
            timeframe="D1",
        )
        assert out["ok"] is False
        assert "not configured" in out["error"]


@pytest.mark.asyncio
async def test_17_metals_dev_spot_gold_adapter():
    global_cache.clear()
    with patch.dict(os.environ, {"METALS_DEV_API_KEY": ""}):
        get_settings.cache_clear()
        off_res = await MetalsDevGoldAdapter().fetch_spot_quote()
        assert off_res.status == QualityStatus.OFFLINE
        assert "METALS_DEV_API_KEY" in off_res.error

    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    ok_resp = httpx.Response(
        status_code=200,
        json={
            "status": "success",
            "currency": "USD",
            "unit": "toz",
            "metals": {"gold": 2668.45},
            "timestamps": {"metal": now_iso},
        },
        request=httpx.Request("GET", "https://api.metals.dev/v1/latest"),
    )
    global_cache.clear()
    with patch.dict(os.environ, {"METALS_DEV_API_KEY": "md-test-key"}):
        get_settings.cache_clear()
        with patch("httpx.AsyncClient.get", new=AsyncMock(return_value=ok_resp)):
            live_res = await MetalsDevGoldAdapter().fetch_spot_quote()
            assert live_res.status == QualityStatus.LIVE
            assert live_res.symbol == "XAUUSD"
            assert live_res.instrument_type == "SPOT"
            assert live_res.data["price"] == 2668.45


@pytest.mark.asyncio
async def test_18_alpha_vantage_gold_silver_spot_adapter():
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    captured_params: dict[str, str] = {}

    async def fake_get(self, url, params=None, **kwargs):
        captured_params.update(params or {})
        return httpx.Response(
            status_code=200,
            json={
                "nominal": "XAUUSD",
                "timestamp": now_str,
                "price": "2675.1250",
            },
            request=httpx.Request("GET", str(url)),
        )

    global_cache.clear()
    with patch.dict(os.environ, {"ALPHA_VANTAGE_API_KEY": "av-test-key"}):
        get_settings.cache_clear()
        with patch("httpx.AsyncClient.get", new=fake_get):
            res = await AlphaVantageGoldAdapter().fetch_spot_quote()
            assert captured_params.get("function") == "GOLD_SILVER_SPOT"
            assert captured_params.get("symbol") == "GOLD"
            assert res.status == QualityStatus.LIVE
            assert res.symbol == "XAUUSD"
            assert res.instrument_type == "SPOT"
            assert res.data["price"] == 2675.125
            assert res.data["price_type"] == "GOLD_SILVER_SPOT"


@pytest.mark.asyncio
async def test_19_openrouter_ai_provider(test_db):
    with patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}):
        get_settings.cache_clear()
        off = await run_ai_analyst_chat(
            test_db,
            provider_id="openrouter",
            model_override=None,
            session_id=None,
            template="macro_summary",
            prompt="test",
            symbol="GC",
            timeframe="D1",
        )
        assert off["ok"] is False
        assert "OPENROUTER_API_KEY" in off["error"]
        assert off["model"] == "openrouter/free"

    captured: dict = {}

    async def fake_post(self, url, headers=None, json=None, **kwargs):
        captured["url"] = str(url)
        captured["model"] = (json or {}).get("model")
        return httpx.Response(
            status_code=200,
            json={
                "choices": [{"message": {"content": "OpenRouter gold summary OK."}}],
                "usage": {"prompt_tokens": 25, "completion_tokens": 8},
            },
            request=httpx.Request("POST", str(url)),
        )

    with patch.dict(os.environ, {"OPENROUTER_API_KEY": "sk-or-v1-test"}):
        get_settings.cache_clear()
        with patch("httpx.AsyncClient.post", new=fake_post):
            ok = await run_ai_analyst_chat(
                test_db,
                provider_id="openrouter",
                model_override=None,
                session_id=None,
                template="bull_vs_bear",
                prompt="Analyze gold",
                symbol="GC",
                timeframe="D1",
            )
            assert ok["ok"] is True
            assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
            assert captured["model"] == "openrouter/free"
            assert ok["model"] == "openrouter/free"
            assert "OpenRouter gold summary OK." in ok["content"]


def test_20_mt5_server_timezone_normalization():
    from backend.app.providers.mt5_bridge import Mt5LocalBridgeAdapter

    now_ep = datetime(2026, 12, 14, 13, 40, 0, tzinfo=timezone.utc).timestamp()
    # Broker server UTC+2 live tick appears 7208s ahead of real UTC
    off_sec = Mt5LocalBridgeAdapter._infer_server_offset_sec(int(now_ep + 7208), None, now_epoch=now_ep)
    assert off_sec == 7200
    # Stale weekend tick (10h behind real UTC) must NOT be shifted forward into LIVE
    stale_off = Mt5LocalBridgeAdapter._infer_server_offset_sec(int(now_ep - 36000), None, now_epoch=now_ep)
    assert stale_off == 0
    # Explicit override always honored
    assert Mt5LocalBridgeAdapter._infer_server_offset_sec(int(now_ep), -5, now_epoch=now_ep) == -18000
