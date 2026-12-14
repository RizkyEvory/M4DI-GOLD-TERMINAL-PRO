"""Module 11 — Strategy Research & Backtesting Engine (Zero Look-Ahead, Walk-Forward, Spread/Slippage)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from backend.app.engines.technical_engine import compute_atr, compute_ema


def _simulate_slice(
    df: pd.DataFrame,
    *,
    fast_ema: int,
    slow_ema: int,
    atr_sl_mult: float,
    tp_rr: float,
    spread: float,
    slippage: float,
    commission_per_trade: float,
    initial_capital: float = 10000.0,
    risk_per_trade_pct: float = 1.0,
) -> dict[str, Any]:
    """Sequential closed-bar simulation with STRICT SL-First intrabar rule and zero future data leakage."""
    if len(df) < max(slow_ema + 5, 30):
        return {
            "total_trades": 0,
            "win_rate": 0.0,
            "profit_factor": 0.0,
            "max_drawdown_pct": 0.0,
            "expectancy_r": 0.0,
            "avg_r_multiple": 0.0,
            "ending_equity": initial_capital,
            "trades": [],
            "equity_curve": [],
        }

    work = df.copy().reset_index(drop=True)
    work["ema_fast"] = compute_ema(work["close"], fast_ema)
    work["ema_slow"] = compute_ema(work["close"], slow_ema)
    work["atr"] = compute_atr(work, 14)

    equity = initial_capital
    peak_eq = initial_capital
    max_dd = 0.0
    trades: list[dict[str, Any]] = []
    equity_curve: list[dict[str, Any]] = []

    in_pos = False
    pos_dir = 0
    entry_px = 0.0
    sl_px = 0.0
    tp_px = 0.0
    risk_dist = 0.0
    entry_time = ""

    start_idx = max(slow_ema, 20)
    cost_price = spread + slippage * 2.0

    for i in range(start_idx, len(work)):
        row = work.iloc[i]
        prev = work.iloc[i - 1]
        ts_str = str(row["timestamp_utc"])

        if in_pos:
            # STRICT SL-FIRST CHECK on bar `i`
            sl_hit = (row["low"] <= sl_px) if pos_dir == 1 else (row["high"] >= sl_px)
            tp_hit = (row["high"] >= tp_px) if pos_dir == 1 else (row["low"] <= tp_px)

            exit_px: float | None = None
            outcome = ""
            if sl_hit:
                exit_px = sl_px
                outcome = "SL_HIT"
            elif tp_hit:
                exit_px = tp_px
                outcome = "TP_HIT"

            if exit_px is not None:
                raw_pnl_pts = (exit_px - entry_px) * pos_dir - cost_price
                r_mult = raw_pnl_pts / max(risk_dist, 1e-6)
                risk_usd = equity * (risk_per_trade_pct / 100.0)
                net_usd = r_mult * risk_usd - commission_per_trade
                equity = max(100.0, equity + net_usd)
                peak_eq = max(peak_eq, equity)
                dd_pct = ((equity - peak_eq) / peak_eq) * 100.0 if peak_eq > 0 else 0.0
                max_dd = min(max_dd, dd_pct)

                trades.append(
                    {
                        "direction": "BUY" if pos_dir == 1 else "SELL",
                        "entry_time": entry_time,
                        "exit_time": ts_str,
                        "entry_price": round(entry_px, 2),
                        "stop_loss": round(sl_px, 2),
                        "take_profit": round(tp_px, 2),
                        "exit_price": round(exit_px, 2),
                        "outcome": outcome,
                        "r_multiple": round(r_mult, 3),
                        "net_usd": round(net_usd, 2),
                    }
                )
                in_pos = False

        # Generate entry strictly on CLOSED bar `i - 1` -> execute at OPEN of bar `i` (ZERO look-ahead!)
        if not in_pos and i >= start_idx + 1:
            p2 = work.iloc[i - 2]
            bull_cross = float(prev["ema_fast"]) > float(prev["ema_slow"]) and float(p2["ema_fast"]) <= float(p2["ema_slow"])
            bear_cross = float(prev["ema_fast"]) < float(prev["ema_slow"]) and float(p2["ema_fast"]) >= float(p2["ema_slow"])
            atr_prev = max(float(prev["atr"]), 0.5)

            if bull_cross:
                in_pos = True
                pos_dir = 1
                entry_px = float(row["open"]) + (spread * 0.5 + slippage)
                risk_dist = atr_prev * atr_sl_mult
                sl_px = entry_px - risk_dist
                tp_px = entry_px + risk_dist * tp_rr
                entry_time = ts_str
            elif bear_cross:
                in_pos = True
                pos_dir = -1
                entry_px = float(row["open"]) - (spread * 0.5 + slippage)
                risk_dist = atr_prev * atr_sl_mult
                sl_px = entry_px + risk_dist
                tp_px = entry_px - risk_dist * tp_rr
                entry_time = ts_str

        equity_curve.append({"timestamp_utc": ts_str, "equity": round(equity, 2)})

    total = len(trades)
    wins = [t for t in trades if t["r_multiple"] > 0]
    losses = [t for t in trades if t["r_multiple"] <= 0]
    gross_win = sum(t["net_usd"] for t in wins) if wins else 0.0
    gross_loss = abs(sum(t["net_usd"] for t in losses)) if losses else 0.0
    r_list = [t["r_multiple"] for t in trades]

    win_rate = round((len(wins) / total) * 100.0, 2) if total > 0 else 0.0
    profit_factor = round(gross_win / gross_loss, 2) if gross_loss > 0 else (9.99 if gross_win > 0 else 0.0)
    avg_r = round(float(np.mean(r_list)), 3) if r_list else 0.0

    return {
        "total_trades": total,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "max_drawdown_pct": round(abs(max_dd), 2),
        "expectancy_r": avg_r,
        "avg_r_multiple": avg_r,
        "ending_equity": round(equity, 2),
        "trades": trades[-100:],
        "equity_curve": equity_curve[-300:],
    }


def run_backtest_research(
    candles: list[dict[str, Any]],
    *,
    symbol: str = "XAUUSD",
    timeframe: str = "H1",
    strategy_name: str = "EMA Cross + ATR Risk Model",
    fast_ema: int = 20,
    slow_ema: int = 50,
    atr_sl_mult: float = 1.5,
    tp_rr: float = 2.0,
    spread: float = 0.30,
    slippage: float = 0.10,
    commission_per_trade: float = 0.0,
    train_ratio: float = 0.70,
    walk_forward_folds: int = 3,
) -> dict[str, Any]:
    """Execute full historical, train/test out-of-sample, and walk-forward backtest with strict zero leakage."""
    if not candles or len(candles) < max(slow_ema + 20, 60):
        return {
            "status": "INSUFFICIENT_DATA",
            "is_hypothetical": True,
            "bar_count": len(candles) if candles else 0,
            "minimum_required": max(slow_ema + 20, 60),
        }

    df = pd.DataFrame(candles).sort_values("timestamp_utc")
    if "is_closed" in df.columns:
        df = df[df["is_closed"] == True]  # noqa: E712
    df = df.reset_index(drop=True)

    split_idx = max(slow_ema + 10, min(len(df) - 15, int(len(df) * train_ratio)))
    in_sample_df = df.iloc[:split_idx].copy()
    out_sample_df = df.iloc[split_idx:].copy()

    full_res = _simulate_slice(
        df,
        fast_ema=fast_ema,
        slow_ema=slow_ema,
        atr_sl_mult=atr_sl_mult,
        tp_rr=tp_rr,
        spread=spread,
        slippage=slippage,
        commission_per_trade=commission_per_trade,
    )
    in_res = _simulate_slice(
        in_sample_df,
        fast_ema=fast_ema,
        slow_ema=slow_ema,
        atr_sl_mult=atr_sl_mult,
        tp_rr=tp_rr,
        spread=spread,
        slippage=slippage,
        commission_per_trade=commission_per_trade,
    )
    oos_res = _simulate_slice(
        out_sample_df,
        fast_ema=fast_ema,
        slow_ema=slow_ema,
        atr_sl_mult=atr_sl_mult,
        tp_rr=tp_rr,
        spread=spread,
        slippage=slippage,
        commission_per_trade=commission_per_trade,
    )

    # Walk-Forward Out-of-Sample Folds
    wf_folds: list[dict[str, Any]] = []
    fold_size = len(df) // (walk_forward_folds + 1)
    if fold_size >= max(slow_ema + 5, 25):
        for f in range(walk_forward_folds):
            test_start = (f + 1) * fold_size
            test_end = min(len(df), test_start + fold_size)
            if test_end - test_start < 20:
                continue
            fold_sim = _simulate_slice(
                df.iloc[test_start:test_end],
                fast_ema=fast_ema,
                slow_ema=slow_ema,
                atr_sl_mult=atr_sl_mult,
                tp_rr=tp_rr,
                spread=spread,
                slippage=slippage,
                commission_per_trade=commission_per_trade,
            )
            wf_folds.append(
                {
                    "fold": f + 1,
                    "start_bar": test_start,
                    "end_bar": test_end,
                    "trades": fold_sim["total_trades"],
                    "win_rate": fold_sim["win_rate"],
                    "expectancy_r": fold_sim["expectancy_r"],
                    "profit_factor": fold_sim["profit_factor"],
                }
            )

    return {
        "status": "OK",
        "is_hypothetical": True,
        "disclaimer": "HYPOTHETICAL BACKTEST RESULTS ONLY. Past simulated performance with spread/slippage assumptions does NOT guarantee future returns.",
        "symbol": symbol,
        "timeframe": timeframe,
        "strategy_name": strategy_name,
        "assumptions": {
            "fast_ema": fast_ema,
            "slow_ema": slow_ema,
            "atr_sl_mult": atr_sl_mult,
            "tp_rr": tp_rr,
            "spread": spread,
            "slippage": slippage,
            "commission_per_trade": commission_per_trade,
            "execution_rule": "Closed bar signal triggers entry at NEXT bar open; STRICT SL-First intrabar check.",
            "train_bars": len(in_sample_df),
            "test_bars": len(out_sample_df),
        },
        "full_sample": full_res,
        "in_sample": {k: in_res[k] for k in ("total_trades", "win_rate", "profit_factor", "max_drawdown_pct", "expectancy_r")},
        "out_of_sample": {k: oos_res[k] for k in ("total_trades", "win_rate", "profit_factor", "max_drawdown_pct", "expectancy_r")},
        "walk_forward": wf_folds,
    }
