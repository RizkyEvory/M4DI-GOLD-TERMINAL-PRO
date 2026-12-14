"""Optional Read-Only Local MetaTrader 5 Data Bridge (never executes real orders)."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from backend.app.config import get_settings
from backend.app.providers.base import ProviderResult
from backend.app.services.data_quality import QualityStatus, classify_freshness, validate_ohlcv_bar


try:
    import MetaTrader5 as mt5  # type: ignore[import-untyped]

    MT5_PACKAGE_AVAILABLE = True
except Exception:
    mt5 = None
    MT5_PACKAGE_AVAILABLE = False


class Mt5LocalBridgeAdapter:
    """Read-only bridge to locally installed & running MT5 terminal."""

    provider_id = "mt5_bridge"

    @staticmethod
    def _tf_map() -> dict[str, int]:
        if not MT5_PACKAGE_AVAILABLE or mt5 is None:
            return {}
        return {
            "M1": mt5.TIMEFRAME_M1,
            "M5": mt5.TIMEFRAME_M5,
            "M15": mt5.TIMEFRAME_M15,
            "M30": mt5.TIMEFRAME_M30,
            "H1": mt5.TIMEFRAME_H1,
            "H4": mt5.TIMEFRAME_H4,
            "D1": mt5.TIMEFRAME_D1,
            "W1": mt5.TIMEFRAME_W1,
        }

    def check_connection(self) -> dict[str, Any]:
        settings = get_settings()
        if not settings.mt5_enabled:
            return {"enabled": False, "connected": False, "reason": "MT5 integration disabled in configuration."}
        if not MT5_PACKAGE_AVAILABLE or mt5 is None:
            return {"enabled": True, "connected": False, "reason": "MetaTrader5 Python package not installed in active venv."}
        if not mt5.initialize():
            err = mt5.last_error()
            return {"enabled": True, "connected": False, "reason": f"MT5 terminal not running or init failed: {err}"}
        info = mt5.terminal_info()
        return {
            "enabled": True,
            "connected": bool(info),
            "terminal_name": getattr(info, "name", "MetaTrader 5") if info else None,
            "build": getattr(info, "build", None) if info else None,
            "read_only": True,
        }

    def fetch_symbol_data(self, internal_symbol: str, timeframe: str = "H1", count: int = 300) -> ProviderResult:
        settings = get_settings()
        if not settings.mt5_enabled:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=internal_symbol,
                instrument_type="SPOT" if internal_symbol == "XAUUSD" else "INDEX",
                status=QualityStatus.OFFLINE,
                error="MT5 bridge is disabled.",
            )
        if not MT5_PACKAGE_AVAILABLE or mt5 is None:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=internal_symbol,
                instrument_type="SPOT" if internal_symbol == "XAUUSD" else "INDEX",
                status=QualityStatus.OFFLINE,
                error="MetaTrader5 Python package unavailable in current environment.",
            )

        t0 = time.perf_counter()
        if not mt5.initialize():
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=internal_symbol,
                instrument_type="SPOT" if internal_symbol == "XAUUSD" else "INDEX",
                status=QualityStatus.OFFLINE,
                error=f"MT5 initialize failed: {mt5.last_error()}",
            )

        broker_symbol = {
            "XAUUSD": settings.mt5_xauusd_symbol,
            "DXY": settings.mt5_dxy_symbol,
            "GC": settings.mt5_gc_symbol,
        }.get(internal_symbol, internal_symbol)

        mt5.symbol_select(broker_symbol, True)
        tick = mt5.symbol_info_tick(broker_symbol)
        sym_info = mt5.symbol_info(broker_symbol)
        tf_val = self._tf_map().get(timeframe)
        if tick is None or sym_info is None or tf_val is None:
            return ProviderResult(
                provider_id=self.provider_id,
                symbol=internal_symbol,
                instrument_type="SPOT" if internal_symbol == "XAUUSD" else "FUTURES",
                status=QualityStatus.OFFLINE,
                latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                error=f"MT5 symbol '{broker_symbol}' or timeframe '{timeframe}' unavailable.",
            )

        rates = mt5.copy_rates_from_pos(broker_symbol, tf_val, 0, count)
        offset_sec = self._infer_server_offset_sec(
            int(tick.time), settings.mt5_server_utc_offset_hours
        )
        candles: list[dict[str, Any]] = []
        if rates is not None and len(rates) > 0:
            total = len(rates)
            for idx, r in enumerate(rates):
                o, h, l, c = float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])
                if not validate_ohlcv_bar(o, h, l, c):
                    continue
                candles.append(
                    {
                        "timestamp_utc": datetime.fromtimestamp(int(r["time"]) - offset_sec, tz=timezone.utc),
                        "open": o,
                        "high": h,
                        "low": l,
                        "close": c,
                        "volume": float(r["tick_volume"]),
                        "is_closed": idx < total - 1,
                    }
                )

        tick_ts = datetime.fromtimestamp(int(tick.time) - offset_sec, tz=timezone.utc)
        mid = round((float(tick.bid) + float(tick.ask)) * 0.5, int(getattr(sym_info, "digits", 2)))
        status = classify_freshness(tick_ts, is_intentionally_delayed=False)

        return ProviderResult(
            provider_id=self.provider_id,
            symbol=internal_symbol,
            instrument_type="SPOT" if internal_symbol == "XAUUSD" else "FUTURES",
            status=status,
            timestamp_utc=tick_ts,
            latency_ms=round((time.perf_counter() - t0) * 1000, 1),
            candles=candles,
            data={
                "symbol": internal_symbol,
                "broker_symbol": broker_symbol,
                "price": mid,
                "bid": float(tick.bid),
                "ask": float(tick.ask),
                "digits": int(getattr(sym_info, "digits", 2)),
                "price_type": "BROKER_LOCAL_TICK",
                "currency": getattr(sym_info, "currency_profit", "USD"),
                "timezone": "UTC",
                "server_utc_offset_hours": offset_sec // 3600,
            },
        )

    @staticmethod
    def _infer_server_offset_sec(
        tick_epoch: int, configured_hours: int | None, now_epoch: float | None = None
    ) -> int:
        if configured_hours is not None:
            return configured_hours * 3600
        now_ep = time.time() if now_epoch is None else now_epoch
        delta_sec = tick_epoch - now_ep
        if delta_sec > 60:
            offset_hours = round(delta_sec / 3600)
            if 1 <= offset_hours <= 14 and abs(delta_sec - offset_hours * 3600) <= 90:
                return offset_hours * 3600
        return 0
