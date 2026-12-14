"""Section 9 — Explainable Macroeconomic & Fundamental Gold Model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def _latest_and_prev(series: list[dict[str, Any]] | None) -> tuple[float | None, float | None, str | None]:
    if not series:
        return None, None, None
    ordered = sorted(series, key=lambda r: str(r.get("observation_date", "")))
    val = float(ordered[-1]["value"])
    prev = float(ordered[-2]["value"]) if len(ordered) >= 2 else None
    obs_date = str(ordered[-1].get("observation_date"))
    return val, prev, obs_date


def _yoy_pct(series: list[dict[str, Any]] | None) -> float | None:
    if not series or len(series) < 13:
        return None
    ordered = sorted(series, key=lambda r: str(r.get("observation_date", "")))
    cur = float(ordered[-1]["value"])
    yr_ago = float(ordered[-13]["value"])
    if yr_ago <= 0:
        return None
    return round(((cur - yr_ago) / yr_ago) * 100.0, 2)


def analyze_fundamentals(
    *,
    macro_map: dict[str, list[dict[str, Any]]],
    dxy_quote: dict[str, Any] | None = None,
    us10y_quote: dict[str, Any] | None = None,
    geopolitical_news_count: int = 0,
) -> dict[str, Any]:
    """Produce transparent multi-factor Gold fundamental scoring without single-variable bias."""
    supporting: list[str] = []
    conflicting: list[str] = []
    missing: list[str] = []
    factors: list[dict[str, Any]] = []
    raw_score = 0.0
    available_weight = 0.0

    # 1. US 10Y Real Yield (DFII10) — primary opportunity-cost driver for Gold
    real_val, real_prev, real_dt = _latest_and_prev(macro_map.get("DFII10"))
    if real_val is not None:
        available_weight += 30.0
        delta = (real_val - real_prev) if real_prev is not None else 0.0
        impact = 0.0
        if delta <= -0.04 or real_val < 1.25:
            impact = 25.0
            supporting.append(f"US 10Y Real Yield ({real_val:.2f}%, Δ={delta:+.2f}%) is easing/low, lowering Gold's opportunity cost.")
        elif delta >= 0.04 or real_val > 2.15:
            impact = -25.0
            conflicting.append(f"Elevated/rising US 10Y Real Yield ({real_val:.2f}%, Δ={delta:+.2f}%) creates headwind for non-yielding Gold.")
        else:
            supporting.append(f"US 10Y Real Yield stable at {real_val:.2f}%.")
        raw_score += impact
        factors.append({"factor": "US 10Y Real Yield (DFII10)", "value": real_val, "delta": round(delta, 4), "date": real_dt, "impact": impact})
    else:
        missing.append("DFII10 (US 10Y TIPS Real Yield)")

    # 2. US 10Y Nominal Yield (DGS10 or market quote) — explicitly distinct from Real Yield
    nom_val, nom_prev, nom_dt = _latest_and_prev(macro_map.get("DGS10"))
    if nom_val is None and us10y_quote and us10y_quote.get("price") is not None:
        nom_val = float(us10y_quote["price"])
        nom_prev = nom_val - float(us10y_quote.get("daily_change") or 0.0)
        nom_dt = str(us10y_quote.get("timestamp_utc") or "")[:10]
    if nom_val is not None:
        available_weight += 15.0
        delta_n = (nom_val - nom_prev) if nom_prev is not None else 0.0
        impact = 12.0 if delta_n < -0.05 else -12.0 if delta_n > 0.05 else 0.0
        raw_score += impact
        if impact > 0:
            supporting.append(f"Nominal US10Y Yield retreating ({nom_val:.2f}%, Δ={delta_n:+.2f}%).")
        elif impact < 0:
            conflicting.append(f"Nominal US10Y Yield climbing ({nom_val:.2f}%, Δ={delta_n:+.2f}%).")
        factors.append({"factor": "US 10Y Nominal Yield (DGS10)", "value": nom_val, "delta": round(delta_n, 4), "date": nom_dt, "impact": impact})
    else:
        missing.append("DGS10 / US10Y Nominal Yield")

    # 3. DXY Index Trend
    if dxy_quote and dxy_quote.get("price") is not None:
        available_weight += 25.0
        dxy_px = float(dxy_quote["price"])
        dxy_chg = float(dxy_quote.get("daily_change_pct") or 0.0)
        impact = 20.0 if dxy_chg <= -0.25 else -20.0 if dxy_chg >= 0.25 else 0.0
        raw_score += impact
        if impact > 0:
            supporting.append(f"DXY weakening ({dxy_px:.2f}, {dxy_chg:+.2f}%), supportive for USD-denominated Gold.")
        elif impact < 0:
            conflicting.append(f"DXY strengthening ({dxy_px:.2f}, {dxy_chg:+.2f}%), pressuring XAUUSD.")
        factors.append({"factor": "US Dollar Index (DXY)", "value": dxy_px, "delta_pct": dxy_chg, "impact": impact})
    else:
        missing.append("DXY Market Feed")

    # 4. Inflation + Fed Policy Context (CPI, Core CPI, PCE, FEDFUNDS)
    cpi_yoy = _yoy_pct(macro_map.get("CPIAUCSL"))
    core_pce_yoy = _yoy_pct(macro_map.get("PCEPILFE"))
    ff_val, ff_prev, ff_dt = _latest_and_prev(macro_map.get("FEDFUNDS"))
    if ff_val is not None:
        available_weight += 15.0
        ff_delta = (ff_val - ff_prev) if ff_prev is not None else 0.0
        impact = 15.0 if ff_delta < -0.05 else -15.0 if ff_delta > 0.05 else 0.0
        raw_score += impact
        if impact > 0:
            supporting.append(f"Fed Funds easing ({ff_val:.2f}%, Δ={ff_delta:+.2f}%), dovish impulse.")
        elif impact < 0:
            conflicting.append(f"Fed Funds tightening ({ff_val:.2f}%, Δ={ff_delta:+.2f}%), hawkish impulse.")
        factors.append({"factor": "Federal Funds Rate", "value": ff_val, "delta": round(ff_delta, 4), "date": ff_dt, "impact": impact})
    else:
        missing.append("FEDFUNDS")

    if cpi_yoy is not None or core_pce_yoy is not None:
        available_weight += 10.0
        inf_ref = core_pce_yoy if core_pce_yoy is not None else cpi_yoy
        assert inf_ref is not None
        # Higher inflation interpreted conditionally alongside real yields
        if inf_ref >= 2.8 and (real_val is None or real_val < 2.0):
            raw_score += 10.0
            supporting.append(f"Sticky inflation ({inf_ref:.2f}% YoY) with contained real yields supports inflation-hedge demand.")
        elif inf_ref >= 3.2 and real_val is not None and real_val >= 2.0:
            conflicting.append(f"Hot inflation ({inf_ref:.2f}% YoY) alongside high real yields ({real_val:.2f}%) risks hawkish Fed response.")
        factors.append({"factor": "Inflation YoY", "cpi_yoy": cpi_yoy, "core_pce_yoy": core_pce_yoy})
    else:
        missing.append("CPIAUCSL / PCEPILFE")

    # 5. Labor Market (UNRATE)
    unrate, unrate_prev, _ = _latest_and_prev(macro_map.get("UNRATE"))
    if unrate is not None:
        available_weight += 5.0
        u_delta = (unrate - unrate_prev) if unrate_prev is not None else 0.0
        if u_delta >= 0.2:
            raw_score += 8.0
            supporting.append(f"Rising US unemployment ({unrate:.1f}%, Δ={u_delta:+.1f}%) increases dovish Fed odds.")
        elif u_delta <= -0.2:
            raw_score -= 6.0
            conflicting.append(f"Tightening US unemployment ({unrate:.1f}%, Δ={u_delta:+.1f}%) reduces urgency for rate cuts.")

    # 6. Geopolitical news cue (explicitly non-guaranteed)
    if geopolitical_news_count >= 2:
        supporting.append(f"{geopolitical_news_count} recent geopolitical headlines noted (potential safe-haven demand; impact NOT guaranteed).")

    normalized_score = max(-100.0, min(100.0, raw_score))
    completeness = min(1.0, available_weight / 95.0)
    confidence = round(max(0.15, completeness * 0.85), 3) if available_weight > 0 else 0.0

    bias = "NEUTRAL"
    if available_weight >= 30.0:
        if normalized_score >= 15.0:
            bias = "BULLISH"
        elif normalized_score <= -15.0:
            bias = "BEARISH"

    return {
        "status": "OK" if available_weight >= 30.0 else "PARTIAL_DATA",
        "fundamental_bias": bias,
        "raw_score": round(raw_score, 2),
        "normalized_score": round(normalized_score, 2),
        "confidence": confidence,
        "completeness_ratio": round(completeness, 3),
        "factors": factors,
        "nominal_vs_real_spread": round(nom_val - real_val, 3) if (nom_val is not None and real_val is not None) else None,
        "supporting_evidence": supporting,
        "conflicting_evidence": conflicting,
        "missing_data": missing,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
