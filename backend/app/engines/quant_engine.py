"""Module 07 — Quantitative Analytics Engine: Synchronized correlations, volatility percentiles, drawdowns, anomalies."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


def _to_return_series(candles: list[dict[str, Any]], col: str = "close") -> pd.Series:
    if not candles:
        return pd.Series(dtype=float)
    df = pd.DataFrame(candles).sort_values("timestamp_utc")
    if "is_closed" in df.columns:
        df = df[df["is_closed"] == True]  # noqa: E712
    idx = pd.to_datetime(df["timestamp_utc"], utc=True)
    s = pd.Series(df[col].astype(float).values, index=idx)
    s = s[~s.index.duplicated(keep="last")]
    return s.pct_change().dropna()


def compute_synchronized_correlation(
    base_candles: list[dict[str, Any]],
    other_candles: list[dict[str, Any]],
    *,
    rolling_window: int = 20,
) -> dict[str, Any]:
    """Compute Pearson, Spearman, and rolling correlations ONLY on overlapping UTC timestamps."""
    r1 = _to_return_series(base_candles)
    r2 = _to_return_series(other_candles)
    aligned = pd.concat([r1.rename("base"), r2.rename("other")], axis=1, join="inner").dropna()
    n = len(aligned)
    if n < 10:
        return {
            "available": False,
            "sample_size": n,
            "pearson": None,
            "pearson_pvalue": None,
            "spearman": None,
            "spearman_pvalue": None,
            "rolling_latest": None,
            "rolling_series": [],
            "limitation": f"Insufficient synchronized overlapping closed bars (n={n}, min=10).",
        }

    pearson_r, pearson_p = stats.pearsonr(aligned["base"], aligned["other"])
    spearman_r, spearman_p = stats.spearmanr(aligned["base"], aligned["other"])
    roll = aligned["base"].rolling(min(rolling_window, n)).corr(aligned["other"]).dropna()
    roll_series = [{"timestamp_utc": ts.isoformat(), "value": round(float(v), 4)} for ts, v in roll.tail(40).items()]

    return {
        "available": True,
        "sample_size": n,
        "pearson": round(float(pearson_r), 4) if not np.isnan(pearson_r) else None,
        "pearson_pvalue": round(float(pearson_p), 5) if not np.isnan(pearson_p) else None,
        "spearman": round(float(spearman_r), 4) if not np.isnan(spearman_r) else None,
        "spearman_pvalue": round(float(spearman_p), 5) if not np.isnan(spearman_p) else None,
        "rolling_latest": round(float(roll.iloc[-1]), 4) if len(roll) > 0 and not np.isnan(roll.iloc[-1]) else None,
        "rolling_series": roll_series,
        "limitation": None if n >= 30 else f"Small sample warning: n={n} (<30 bars).",
    }


def analyze_quantitative(
    gold_candles: list[dict[str, Any]],
    *,
    dxy_candles: list[dict[str, Any]] | None = None,
    us10y_candles: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute statistical risk, volatility percentiles, return distribution, anomalies, and cross-correlations."""
    if not gold_candles or len(gold_candles) < 30:
        return {
            "status": "INSUFFICIENT_DATA",
            "sample_size": len(gold_candles) if gold_candles else 0,
            "minimum_required": 30,
        }

    df = pd.DataFrame(gold_candles).sort_values("timestamp_utc").reset_index(drop=True)
    if "is_closed" in df.columns:
        df = df[df["is_closed"] == True].reset_index(drop=True)  # noqa: E712

    if len(df) < 25:
        return {"status": "INSUFFICIENT_CLOSED_BARS", "sample_size": len(df), "minimum_required": 25}

    closes = df["close"].astype(float)
    returns = closes.pct_change().dropna()
    ranges = (df["high"].astype(float) - df["low"].astype(float)) / closes

    # Rolling std & volatility percentile
    rolling_std = returns.rolling(20).std().dropna()
    current_vol = float(rolling_std.iloc[-1]) if len(rolling_std) > 0 else float(returns.std())
    hist_vol = float(returns.std())
    vol_percentile = float((rolling_std <= current_vol).mean() * 100.0) if len(rolling_std) > 0 else 50.0

    # Maximum drawdown on series
    cum_max = closes.cummax()
    dd_series = (closes - cum_max) / cum_max * 100.0
    max_dd_pct = float(dd_series.min())
    current_dd_pct = float(dd_series.iloc[-1])

    # Return distribution histogram
    ret_pct = returns * 100.0
    hist_counts, hist_edges = np.histogram(ret_pct, bins=15)
    histogram = [
        {"bin_start": round(float(hist_edges[i]), 3), "bin_end": round(float(hist_edges[i + 1]), 3), "count": int(hist_counts[i])}
        for i in range(len(hist_counts))
    ]

    # Z-score anomaly detection (|z| >= 2.5)
    mean_ret = float(returns.mean())
    std_ret = float(returns.std()) if float(returns.std()) > 0 else 1e-9
    z_scores = (returns - mean_ret) / std_ret
    anomalies: list[dict[str, Any]] = []
    for idx, z in z_scores.items():
        if abs(float(z)) >= 2.5:
            anomalies.append(
                {
                    "timestamp_utc": str(df.loc[idx, "timestamp_utc"]),
                    "return_pct": round(float(returns.loc[idx] * 100.0), 3),
                    "z_score": round(float(z), 2),
                }
            )

    # Market reaction study: average next-bar & 3-bar forward return after large |z| >= 1.8 shock
    large_up = returns[z_scores >= 1.8].index
    large_dn = returns[z_scores <= -1.8].index
    fwd_1 = returns.shift(-1)
    reaction_study = {
        "after_positive_shock_count": int(len(large_up)),
        "after_positive_shock_avg_next_pct": round(float(fwd_1.loc[large_up].dropna().mean() * 100.0), 4) if len(large_up) > 0 else None,
        "after_negative_shock_count": int(len(large_dn)),
        "after_negative_shock_avg_next_pct": round(float(fwd_1.loc[large_dn].dropna().mean() * 100.0), 4) if len(large_dn) > 0 else None,
    }

    corr_dxy = compute_synchronized_correlation(gold_candles, dxy_candles or [])
    corr_us10y = compute_synchronized_correlation(gold_candles, us10y_candles or [])

    # Quant bias contribution (-100 to +100): mean-reversion vs momentum z-score + DXY correlation confirmation
    latest_z = float(z_scores.iloc[-1])
    q_score = 0.0
    if latest_z > 0.5:
        q_score += min(40.0, latest_z * 15.0)
    elif latest_z < -0.5:
        q_score += max(-40.0, latest_z * 15.0)

    # Historical Sharpe-like drift over last 20 bars
    recent_20 = returns.tail(20)
    drift_t = float(recent_20.mean() / (recent_20.std() + 1e-9)) * np.sqrt(len(recent_20))
    q_score += float(np.clip(drift_t * 20.0, -45.0, 45.0))
    if corr_dxy.get("available") and corr_dxy.get("pearson") is not None:
        if float(corr_dxy["pearson"]) < -0.35:
            q_score += 15.0 if drift_t > 0 else -15.0

    q_score = float(np.clip(q_score, -100.0, 100.0))
    q_bias = "BULLISH" if q_score >= 15 else "BEARISH" if q_score <= -15 else "NEUTRAL"

    return {
        "status": "OK",
        "sample_size": int(len(df)),
        "current_rolling_vol_pct": round(current_vol * 100.0, 4),
        "historical_vol_pct": round(hist_vol * 100.0, 4),
        "volatility_percentile": round(vol_percentile, 2),
        "max_drawdown_pct": round(max_dd_pct, 3),
        "current_drawdown_pct": round(current_dd_pct, 3),
        "range_stats": {
            "avg_bar_range_pct": round(float(ranges.mean() * 100.0), 4),
            "median_bar_range_pct": round(float(ranges.median() * 100.0), 4),
            "max_bar_range_pct": round(float(ranges.max() * 100.0), 4),
        },
        "distribution": {
            "mean_return_pct": round(mean_ret * 100.0, 4),
            "std_return_pct": round(std_ret * 100.0, 4),
            "skewness": round(float(stats.skew(returns)), 3),
            "kurtosis": round(float(stats.kurtosis(returns)), 3),
            "latest_z_score": round(latest_z, 3),
            "histogram": histogram,
        },
        "anomalies": anomalies[-10:],
        "reaction_study": reaction_study,
        "correlations": {
            "gold_vs_dxy": corr_dxy,
            "gold_vs_us10y": corr_us10y,
        },
        "quant_bias": q_bias,
        "quant_score": round(q_score, 2),
    }
