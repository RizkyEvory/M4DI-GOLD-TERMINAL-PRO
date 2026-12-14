"""API Integration Tests: Database initialization, CSV import, Settings masking, Backup, Calendar."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app


def test_api_integration_end_to_end():
    with TestClient(app) as client:
        # 1. Health endpoint
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["database_ok"] is True

        # 2. Symbols distinguish XAUUSD Spot vs GC Futures
        syms = client.get("/api/market/symbols").json()["symbols"]
        sym_map = {s["symbol"]: s["instrument_type"] for s in syms}
        assert sym_map["XAUUSD"] == "SPOT"
        assert sym_map["GC"] == "FUTURES"

        # 3. Settings NEVER leak raw secrets
        st = client.get("/api/system/settings").json()
        assert "alpha_vantage_api_key" not in st
        assert "alpha_vantage_api_key_masked" in st

        # 4. CSV candle import + readback (refresh=False)
        csv_body = (
            "timestamp_utc,open,high,low,close,volume\n"
            "2026-12-01T00:00:00Z,2600,2620,2595,2615,1200\n"
            "2026-12-02T00:00:00Z,2615,2630,2610,2625,1300\n"
        )
        imp = client.post("/api/market/import-csv", json={"symbol": "DXY", "timeframe": "D1", "csv_text": csv_body})
        assert imp.status_code == 200
        assert imp.json()["errors"] == []

        # 5. Manual Economic Calendar event & filter
        ev = client.post(
            "/api/calendar/events",
            json={
                "event_name": "Integration Test NFP",
                "currency": "USD",
                "country": "United States",
                "scheduled_utc": "2026-12-18T13:30:00Z",
                "impact_level": "HIGH",
            },
        )
        assert ev.status_code == 200
        cal = client.get("/api/calendar?impact=HIGH").json()
        assert any(e["event_name"] == "Integration Test NFP" for e in cal["events"])

        # 6. Providers & DB Backup
        provs = client.get("/api/system/providers").json()["providers"]
        assert len(provs) >= 8
        bkp = client.post("/api/system/backup")
        assert bkp.status_code == 200
        assert bkp.json()["size_bytes"] > 0
