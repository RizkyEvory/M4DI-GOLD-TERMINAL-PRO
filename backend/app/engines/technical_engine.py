"""Module 06 — Technical Laboratory: Non-repainting closed-bar analysis, EMAs, ATR, Structure (BOS/CHoCH), S/R."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def compute_ema(series: pd.Series, period: int) -> pd.Series:
    return series.ewm(span=period, adjust=False).mean()


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"]
    low = df["low"]
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1.0 / period, adjust=False).mean()


def detect_confirmed_swings(df: pd.DataFrame, left: int = 4, right: int = 4) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Detect swing highs/lows ONLY after `right` closed bars confirm the pivot (zero look-ahead)."""
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    times = df["timestamp_utc"].tolist()
    n = len(df)
    swing_highs: list[dict[str, Any]] = []
    swing_lows: list[dict[str, Any]] = []

    for i in range(left, n - right):
        win_h = highs[i - left : i + right + 1]
        win_l = lows[i - left : i + right + 1]
        if highs[i] == np.max(win_h) and np.sum(win_h == highs[i]) >= 1:
            swing_highs.append({"index": i, "confirmed_at": i + right, "price": float(highs[i]), "timestamp": times[i]})
        if lows[i] == np.min(win_l) and np.sum(win_l == lows[i]) >= 1:
            swing_lows.append({"index": i, "confirmed_at": i + right, "price": float(lows[i]), "timestamp": times[i]})
    return swing_highs, swing_lows


def analyze_technical(candles: list[dict[str, Any]], *, swing_len: int = 4) -> dict[str, Any]:
    """Run complete non-repainting technical analysis strictly separating closed vs provisional intrabar data."""
    if not candles or len(candles) < 30:
        return {
            "status": "INSUFFICIENT_DATA",
            "bar_count": len(candles) if candles else 0,
            "minimum_required": 30,
        }

    raw_df = pd.DataFrame(candles).sort_values("timestamp_utc").reset_index(drop=True)
    provisional_bar = None
    if "is_closed" in raw_df.columns and not bool(raw_df.iloc[-1]["is_closed"]):
        provisional_bar = {
            "timestamp_utc": raw_df.iloc[-1]["timestamp_utc"],
            "open": float(raw_df.iloc[-1]["open"]),
            "high": float(raw_df.iloc[-1]["high"]),
            "low": float(raw_df.iloc[-1]["low"]),
            "close": float(raw_df.iloc[-1]["close"]),
            "note": "Provisional forming bar excluded from confirmed technical signals.",
        }
        df = raw_df.iloc[:-1].copy().reset_index(drop=True)
    else:
        df = raw_df

    if len(df) < 25:
        return {
            "status": "INSUFFICIENT_CLOSED_BARS",
            "bar_count": len(df),
            "minimum_required": 25,
            "provisional_intrabar": provisional_bar,
        }

    for period in (20, 50, 100, 200):
        df[f"ema_{period}"] = compute_ema(df["close"], period)

    df["atr_14"] = compute_atr(df, 14)
    df["returns"] = df["close"].pct_change()
    df["rolling_vol_20"] = df["returns"].rolling(20).std()

    last = df.iloc[-1]
    prev = df.iloc[-2]
    close = float(last["close"])
    atr14 = float(last["atr_14"]) if not pd.isna(last["atr_14"]) else float((last["high"] - last["low"]))

    ema_values = {
        "ema_20": round(float(last["ema_20"]), 4),
        "ema_50": round(float(last["ema_50"]), 4),
        "ema_100": round(float(last["ema_100"]), 4) if len(df) >= 100 else None,
        "ema_200": round(float(last["ema_200"]), 4) if len(df) >= 200 else None,
    }

    # Market Structure (BOS / CHoCH) on confirmed closed bars without look-ahead
    swing_highs, swing_lows = detect_confirmed_swings(df, left=swing_len, right=swing_len)
    trend = 0  # +1 bull, -1 bear
    active_hi = None
    active_lo = None
    hi_broken = False
    lo_broken = False
    structure_events: list[dict[str, Any]] = []

    sh_by_conf: dict[int, dict[str, Any]] = {s["confirmed_at"]: s for s in swing_highs}
    sl_by_conf: dict[int, dict[str, Any]] = {s["confirmed_at"]: s for s in swing_lows}

    closes = df["close"].to_numpy()
    times = df["timestamp_utc"].tolist()

    for i in range(len(df)):
        if i in sh_by_conf:
            active_hi = sh_by_conf[i]["price"]
            hi_broken = False
        if i in sl_by_conf:
            active_lo = sl_by_conf[i]["price"]
            lo_broken = False

        c_i = float(closes[i])
        if active_hi is not None and not hi_broken and c_i > active_hi:
            hi_broken = True
            ev_type = "CHoCH_BULL" if trend == -1 else "BOS_BULL"
            trend = 1
            structure_events.append({"type": ev_type, "level": round(active_hi, 4), "timestamp_utc": times[i], "index": i})
        elif active_lo is not None and not lo_broken and c_i < active_lo:
            lo_broken = True
            ev_type = "CHoCH_BEAR" if trend == 1 else "BOS_BEAR"
            trend = -1
            structure_events.append({"type": ev_type, "level": round(active_lo, 4), "timestamp_utc": times[i], "index": i})

    # Support & Resistance from recent confirmed pivots
    resistance_levels = sorted({round(s["price"], 2) for s in swing_highs[-6:]})
    support_levels = sorted({round(s["price"], 2) for s in swing_lows[-6:]})

    # Breakout & Range Detection
    recent_20_high = float(df["high"].iloc[-21:-1].max())
    recent_20_low = float(df["low"].iloc[-21:-1].min())
    breakout_state = "NONE"
    if close > recent_20_high:
        breakout_state = "BULLISH_BREAKOUT"
    elif close < recent_20_low:
        breakout_state = "BEARISH_BREAKOUT"

    range_width = recent_20_high - recent_20_low
    range_compression = (range_width / atr14) if atr14 > 0 else 0.0
    is_ranging = abs(float(last["ema_20"]) - float(last["ema_50"])) < atr14 * 0.45 and breakout_state == "NONE"

    # Momentum & Trend Strength (EMA slope + return persistence)
    ema20_slope = float(last["ema_20"] - df["ema_20"].iloc[-6]) if len(df) >= 6 else 0.0
    momentum_norm = np.clip(ema20_slope / max(atr14, 1e-6), -3.0, 3.0) / 3.0

    # Volume statistics only if supplied by provider
    vol_stats: dict[str, Any] = {"available": False, "reason": "Provider does not supply Spot FX volume"}
    if "volume" in df.columns and df["volume"].dropna().shape[0] >= 20:
        vols = df["volume"].dropna()
        v_mean = float(vols.tail(20).mean())
        v_last = float(vols.iloc[-1])
        vol_stats = {
            "available": True,
            "last_volume": round(v_last, 2),
            "avg_volume_20": round(v_mean, 2),
            "relative_volume": round(v_last / v_mean, 3) if v_mean > 0 else None,
        }

    # Normalized Technical Score (-100 to +100)
    score = 0.0
    score += 30.0 if close > float(last["ema_20"]) else -30.0
    score += 25.0 if float(last["ema_20"]) > float(last["ema_50"]) else -25.0
    if ema_values["ema_200"] is not None:
        score += 15.0 if close > ema_values["ema_200"] else -15.0
    score += 20.0 * trend
    score += 10.0 * float(momentum_norm)
    score = float(np.clip(score, -100.0, 100.0))

    bias = "BULLISH" if score >= 20 else "BEARISH" if score <= -20 else "NEUTRAL"

    return {
        "status": "OK",
        "confirmed_bar_timestamp_utc": last["timestamp_utc"],
        "closed_bar_count": len(df),
        "last_close": round(close, 4),
        "prev_close": round(float(prev["close"]), 4),
        "atr_14": round(atr14, 4),
        "rolling_volatility_20": round(float(last["rolling_vol_20"]) * 100.0, 4) if not pd.isna(last["rolling_vol_20"]) else None,
        "emas": ema_values,
        "structure": {
            "trend": "BULLISH" if trend == 1 else "BEARISH" if trend == -1 else "RANGING",
            "active_swing_high": round(active_hi, 4) if active_hi is not None else None,
            "active_swing_low": round(active_lo, 4) if active_lo is not None else None,
            "recent_events": structure_events[-8:],
        },
        "support_levels": support_levels,
        "resistance_levels": resistance_levels,
        "breakout_state": breakout_state,
        "is_ranging": is_ranging,
        "range_width_atr": round(range_compression, 2),
        "momentum_normalized": round(float(momentum_norm), 3),
        "volume_stats": vol_stats,
        "technical_bias": bias,
        "technical_score": round(score, 2),
        "provisional_intrabar": provisional_bar,
    }
