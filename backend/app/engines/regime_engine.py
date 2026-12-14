"""Module 08 — Deterministic Explainable Market Regime Engine (7 Regimes, Zero Unexplained Black-Box ML)."""

from __future__ import annotations

from typing import Any


def detect_market_regime(technical: dict[str, Any], quant: dict[str, Any]) -> dict[str, Any]:
    """Classify current market state using explicit rules, evidence, thresholds, and invalidation conditions."""
    if technical.get("status") != "OK" or quant.get("status") != "OK":
        return {
            "status": "INSUFFICIENT_DATA",
            "primary_regime": "UNKNOWN",
            "volatility_regime": "UNKNOWN",
            "confidence": 0.0,
            "evidence": ["Technical or Quantitative closed-bar input unavailable."],
            "thresholds": {},
            "invalidating_conditions": [],
        }

    close = float(technical["last_close"])
    emas = technical["emas"]
    ema20 = float(emas["ema_20"])
    ema50 = float(emas["ema_50"])
    atr14 = max(float(technical["atr_14"]), 1e-6)
    struct_trend = technical["structure"]["trend"]
    breakout_state = technical["breakout_state"]
    is_ranging = bool(technical["is_ranging"])
    vol_pct = float(quant["volatility_percentile"])

    thresholds = {
        "high_volatility_percentile": 75.0,
        "low_volatility_percentile": 25.0,
        "trend_ema_separation_min_atr": 0.45,
        "breakout_lookback_bars": 20,
    }

    # 1. Volatility Classification
    if vol_pct >= thresholds["high_volatility_percentile"]:
        vol_regime = "High volatility"
    elif vol_pct <= thresholds["low_volatility_percentile"]:
        vol_regime = "Low volatility"
    else:
        vol_regime = "Normal volatility"

    ema_sep_atr = abs(ema20 - ema50) / atr14
    evidence: list[str] = [
        f"EMA20 ({ema20:.2f}) vs EMA50 ({ema50:.2f}) separation = {ema_sep_atr:.2f} ATR",
        f"Confirmed structure trend = {struct_trend}",
        f"Volatility percentile = {vol_pct:.1f}%",
        f"Breakout status = {breakout_state}",
    ]

    # 2. Primary Directional / Structural Regime
    recent_events = technical["structure"].get("recent_events") or []
    latest_ev = recent_events[-1]["type"] if recent_events else ""

    if breakout_state == "BULLISH_BREAKOUT" or breakout_state == "BEARISH_BREAKOUT":
        primary_regime = "Breakout"
        confidence = 0.78 if vol_pct >= 50 else 0.64
        invalidation = [
            f"Close back inside prior 20-bar range reverses {breakout_state}.",
            "Failure to sustain EMA20 alignment invalidates expansion.",
        ]
    elif "CHoCH" in latest_ev and ((latest_ev == "CHoCH_BULL" and close < ema50) or (latest_ev == "CHoCH_BEAR" and close > ema50)):
        primary_regime = "Potential regime transition"
        confidence = 0.62
        invalidation = [
            f"Break beyond prior macro swing invalidates {latest_ev} reversal signal.",
            "Returning to prior EMA alignment restores previous trend regime.",
        ]
    elif close > ema20 > ema50 and ema_sep_atr >= thresholds["trend_ema_separation_min_atr"] and struct_trend == "BULLISH":
        primary_regime = "Trending bullish"
        confidence = min(0.92, 0.65 + ema_sep_atr * 0.12)
        invalidation = [
            f"Confirmed close below EMA50 ({ema50:.2f}) and CHoCH_BEAR.",
            f"Break below active swing low ({technical['structure'].get('active_swing_low')}).",
        ]
    elif close < ema20 < ema50 and ema_sep_atr >= thresholds["trend_ema_separation_min_atr"] and struct_trend == "BEARISH":
        primary_regime = "Trending bearish"
        confidence = min(0.92, 0.65 + ema_sep_atr * 0.12)
        invalidation = [
            f"Confirmed close above EMA50 ({ema50:.2f}) and CHoCH_BULL.",
            f"Break above active swing high ({technical['structure'].get('active_swing_high')}).",
        ]
    elif is_ranging or ema_sep_atr < thresholds["trend_ema_separation_min_atr"]:
        primary_regime = "Sideways"
        confidence = 0.70 if vol_pct < 60 else 0.55
        invalidation = [
            "Confirmed 20-bar range breakout with ATR expansion invalidates sideways classification."
        ]
    else:
        primary_regime = "Potential regime transition"
        confidence = 0.56
        invalidation = ["Wait for clear EMA alignment + confirmed BOS."]

    return {
        "status": "OK",
        "primary_regime": primary_regime,
        "volatility_regime": vol_regime,
        "confidence": round(confidence, 3),
        "evidence": evidence,
        "thresholds": thresholds,
        "invalidating_conditions": invalidation,
        "disclaimer": "Deterministic classification based on closed-bar rules; never guarantees future regime persistence.",
    }
