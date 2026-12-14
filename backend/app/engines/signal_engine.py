"""Module 10 — Explainable Signal & Risk Engine enforcing all 7 non-repainting & data-quality rules."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.app.services.data_quality import QualityStatus


WEIGHTS = {"fundamental": 0.40, "technical": 0.35, "quantitative": 0.25}


def generate_signal_decision(
    *,
    symbol: str,
    timeframe: str,
    data_quality: str,
    fundamental: dict[str, Any],
    technical: dict[str, Any],
    quant: dict[str, Any],
    regime: dict[str, Any],
    min_confidence: float = 0.55,
) -> dict[str, Any]:
    """Generate transparent analytical scenario; blocks signals on stale, incomplete, or low-confidence inputs."""
    missing_inputs: list[str] = []
    if data_quality in (QualityStatus.STALE.value, QualityStatus.OFFLINE.value, QualityStatus.UNVERIFIED.value):
        return _no_signal(
            symbol=symbol,
            timeframe=timeframe,
            data_quality=data_quality,
            reason=f"Rule 1/3 Blocked: Price data quality is '{data_quality}'. Never generate signals from stale or unverified feeds.",
            missing_inputs=["Fresh LIVE or DELAYED market candles"],
            fundamental=fundamental,
            technical=technical,
            quant=quant,
        )

    if technical.get("status") != "OK":
        missing_inputs.append("Closed-bar Technical Analysis (>=30 candles)")
    if quant.get("status") != "OK":
        missing_inputs.append("Quantitative Analytics (>=30 closed bars)")
    if fundamental.get("status") not in ("OK", "PARTIAL_DATA") or not fundamental.get("factors"):
        missing_inputs.append("Fundamental macro inputs (DFII10/DGS10/DXY)")

    if technical.get("status") != "OK" or quant.get("status") != "OK":
        return _no_signal(
            symbol=symbol,
            timeframe=timeframe,
            data_quality=data_quality,
            reason="Rule 2 Blocked: Essential technical or quantitative closed-bar inputs are missing.",
            missing_inputs=missing_inputs,
            fundamental=fundamental,
            technical=technical,
            quant=quant,
        )

    f_score = float(fundamental.get("normalized_score", 0.0))
    t_score = float(technical.get("technical_score", 0.0))
    q_score = float(quant.get("quant_score", 0.0))

    total_score = (
        f_score * WEIGHTS["fundamental"]
        + t_score * WEIGHTS["technical"]
        + q_score * WEIGHTS["quantitative"]
    )

    f_conf = float(fundamental.get("confidence", 0.3))
    r_conf = float(regime.get("confidence", 0.55))
    q_sample = int(quant.get("sample_size", 0))
    q_conf = min(1.0, q_sample / 100.0)
    overall_conf = round((f_conf * 0.35 + r_conf * 0.40 + q_conf * 0.25), 3)

    # Rule 7: Strictly separate Directional Market Bias, Technical Setup, and Trade Entry Confirmation
    directional_bias = "BULLISH" if total_score >= 18.0 else "BEARISH" if total_score <= -18.0 else "NEUTRAL"
    struct_trend = technical["structure"]["trend"]
    breakout_state = technical["breakout_state"]
    close = float(technical["last_close"])
    atr14 = max(float(technical["atr_14"]), 0.01)
    ema20 = float(technical["emas"]["ema_20"])

    if directional_bias == "BULLISH" and struct_trend == "BULLISH" and (close > ema20 or breakout_state == "BULLISH_BREAKOUT"):
        setup_status = "VALID_PULLBACK_OR_BREAKOUT_SETUP"
        entry_confirmed = abs(close - ema20) <= atr14 * 1.5 or breakout_state == "BULLISH_BREAKOUT"
    elif directional_bias == "BEARISH" and struct_trend == "BEARISH" and (close < ema20 or breakout_state == "BEARISH_BREAKOUT"):
        setup_status = "VALID_PULLBACK_OR_BREAKOUT_SETUP"
        entry_confirmed = abs(close - ema20) <= atr14 * 1.5 or breakout_state == "BEARISH_BREAKOUT"
    else:
        setup_status = "BIAS_ONLY_NO_CONFIRMED_ENTRY"
        entry_confirmed = False

    if overall_conf < min_confidence:
        signal_output = "NO_SIGNAL"
        setup_status = "BLOCKED_LOW_CONFIDENCE"
    elif directional_bias == "NEUTRAL":
        signal_output = "NEUTRAL"
    else:
        signal_output = directional_bias

    # Scenario prices strictly from confirmed closed-bar ATR & structure
    supports = technical.get("support_levels") or []
    resistances = technical.get("resistance_levels") or []
    entry_px: float | None = None
    sl_px: float | None = None
    tp_px: float | None = None
    rr_ratio: float | None = None
    invalidation: list[str] = list(regime.get("invalidating_conditions") or [])

    if signal_output == "BULLISH":
        entry_px = round(close, 2)
        struct_lo = technical["structure"].get("active_swing_low")
        raw_sl = min(float(struct_lo), close - atr14 * 1.2) if struct_lo else (close - atr14 * 1.5)
        sl_px = round(min(raw_sl, close - atr14 * 0.8), 2)
        risk = max(entry_px - sl_px, 0.01)
        tp_target = max(entry_px + risk * 2.0, max([r for r in resistances if r > entry_px], default=entry_px + risk * 2.0))
        tp_px = round(tp_target, 2)
        rr_ratio = round((tp_px - entry_px) / risk, 2)
        invalidation.append(f"Confirmed closed bar below {sl_px:.2f} invalidates bullish scenario.")
    elif signal_output == "BEARISH":
        entry_px = round(close, 2)
        struct_hi = technical["structure"].get("active_swing_high")
        raw_sl = max(float(struct_hi), close + atr14 * 1.2) if struct_hi else (close + atr14 * 1.5)
        sl_px = round(max(raw_sl, close + atr14 * 0.8), 2)
        risk = max(sl_px - entry_px, 0.01)
        tp_target = min(entry_px - risk * 2.0, min([s for s in supports if s < entry_px], default=entry_px - risk * 2.0))
        tp_px = round(tp_target, 2)
        rr_ratio = round((entry_px - tp_px) / risk, 2)
        invalidation.append(f"Confirmed closed bar above {sl_px:.2f} invalidates bearish scenario.")

    supporting = list(fundamental.get("supporting_evidence") or [])
    conflicting = list(fundamental.get("conflicting_evidence") or [])
    supporting.append(f"Technical Bias = {technical['technical_bias']} (score={t_score:.1f}/100, structure={struct_trend}).")
    supporting.append(f"Quantitative Bias = {quant['quant_bias']} (score={q_score:.1f}/100, n={q_sample}).")
    if regime.get("primary_regime"):
        supporting.append(f"Regime = {regime['primary_regime']} | {regime['volatility_regime']}.")

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "confirmed_bar_timestamp_utc": technical.get("confirmed_bar_timestamp_utc"),
        "signal_output": signal_output,
        "directional_bias": directional_bias,
        "setup_status": setup_status,
        "entry_confirmed": entry_confirmed,
        "weights_note": "Initial research weights: 40% Fundamental / 35% Technical / 25% Quantitative (not proven optimal).",
        "scores": {
            "fundamental": round(f_score, 2),
            "technical": round(t_score, 2),
            "quantitative": round(q_score, 2),
            "weighted_total": round(total_score, 2),
        },
        "confidence": overall_conf,
        "min_confidence_threshold": min_confidence,
        "scenario": {
            "entry": entry_px,
            "stop_loss": sl_px,
            "take_profit": tp_px,
            "risk_reward": rr_ratio,
            "invalidation": invalidation,
        },
        "supporting_evidence": supporting,
        "conflicting_evidence": conflicting,
        "missing_data": missing_inputs + list(fundamental.get("missing_data") or []),
        "data_quality": data_quality,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "Analytical decision support only. No profit guarantee. Closed-bar non-repainting evaluation.",
    }


def _no_signal(
    *,
    symbol: str,
    timeframe: str,
    data_quality: str,
    reason: str,
    missing_inputs: list[str],
    fundamental: dict[str, Any],
    technical: dict[str, Any],
    quant: dict[str, Any],
) -> dict[str, Any]:
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "confirmed_bar_timestamp_utc": technical.get("confirmed_bar_timestamp_utc"),
        "signal_output": "NO_SIGNAL",
        "directional_bias": "NEUTRAL",
        "setup_status": "BLOCKED",
        "entry_confirmed": False,
        "weights_note": "Initial research weights: 40% Fundamental / 35% Technical / 25% Quantitative.",
        "scores": {
            "fundamental": round(float(fundamental.get("normalized_score", 0.0)), 2),
            "technical": round(float(technical.get("technical_score", 0.0)), 2),
            "quantitative": round(float(quant.get("quant_score", 0.0)), 2),
            "weighted_total": 0.0,
        },
        "confidence": 0.0,
        "scenario": {"entry": None, "stop_loss": None, "take_profit": None, "risk_reward": None, "invalidation": [reason]},
        "supporting_evidence": [],
        "conflicting_evidence": [reason],
        "missing_data": missing_inputs,
        "data_quality": data_quality,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "Signal intentionally withheld under Data Quality / Completeness safeguards.",
    }
