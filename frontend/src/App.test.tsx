import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { QualityBadge } from './components/QualityBadge';
import { formatTimestampInTz } from './services/api';
import { App } from './App';

describe('M4DI~UciH4 GOLD TERMINAL PRO Frontend Unit Tests', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          symbol: 'GC',
          timeframe: 'D1',
          display_timezone: 'Asia/Jakarta',
          quotes: {
            XAUUSD: { symbol: 'XAUUSD', instrument_type: 'SPOT', provider_id: 'alpha_vantage', price: null, data_quality_status: 'OFFLINE' },
            GC: { symbol: 'GC', instrument_type: 'FUTURES', provider_id: 'yahoo_finance', price: 2650.5, daily_change_pct: 0.45, data_quality_status: 'DELAYED' },
          },
          candles_meta: { provider_id: 'yahoo_finance', instrument_type: 'FUTURES', data_quality_status: 'DELAYED', count: 50, limitations: [] },
          fundamental: { fundamental_bias: 'NEUTRAL', normalized_score: 0, completeness_ratio: 0.5, factors: [], supporting_evidence: [], conflicting_evidence: [], missing_data: [] },
          technical: { status: 'OK', technical_bias: 'BULLISH', technical_score: 35, structure: { trend: 'BULLISH', recent_events: [] }, emas: { ema_20: 2640, ema_50: 2610 }, atr_14: 22.5, closed_bar_count: 50, breakout_state: 'NONE', is_ranging: false, range_width_atr: 2.1, momentum_normalized: 0.4, support_levels: [], resistance_levels: [], volume_stats: { available: false, reason: 'N/A' } },
          quant: { status: 'OK', quant_bias: 'NEUTRAL', quant_score: 5, sample_size: 50, volatility_percentile: 45, current_rolling_vol_pct: 0.9, historical_vol_pct: 1.1, max_drawdown_pct: -4.2, distribution: { histogram: [], skewness: 0.1, kurtosis: 0.2, latest_z_score: 0.3 }, anomalies: [], reaction_study: {}, correlations: { gold_vs_dxy: {}, gold_vs_us10y: {} } },
          regime: { primary_regime: 'Trending bullish', volatility_regime: 'Normal volatility', confidence: 0.72, evidence: [], thresholds: {}, invalidating_conditions: [] },
          signal: { signal_output: 'BULLISH', directional_bias: 'BULLISH', setup_status: 'VALID_PULLBACK_OR_BREAKOUT_SETUP', entry_confirmed: true, scores: { fundamental: 0, technical: 35, quantitative: 5, weighted_total: 13.5 }, confidence: 0.65, data_quality: 'DELAYED', scenario: { entry: 2650, stop_loss: 2610, take_profit: 2730, risk_reward: 2.0, invalidation: [] }, supporting_evidence: [], conflicting_evidence: [], missing_data: [] },
          latest_news: [],
          upcoming_events: [],
        }),
      })
    );
  });

  it('renders QualityBadge for LIVE, STALE, and OFFLINE accurately', () => {
    const { rerender } = render(<QualityBadge status="LIVE" />);
    expect(screen.getByText('LIVE')).toBeTruthy();
    rerender(<QualityBadge status="STALE" />);
    expect(screen.getByText('STALE')).toBeTruthy();
    rerender(<QualityBadge status="OFFLINE" />);
    expect(screen.getByText('OFFLINE')).toBeTruthy();
  });

  it('converts UTC timestamp to Asia/Jakarta cleanly', () => {
    const out = formatTimestampInTz('2026-12-14T12:00:00Z', 'Asia/Jakarta');
    expect(out).toContain('19:00:00');
  });

  it('renders all 12 navigation tabs and switches module views', () => {
    render(<App />);
    expect(screen.getAllByText(/M4DI~UciH4/i).length).toBeGreaterThanOrEqual(1);
    const tabs = [
      'COMMAND CENTER',
      'MARKET',
      'MACRO',
      'CALENDAR',
      'NEWS',
      'TECHNICAL',
      'QUANT',
      'REGIME',
      'AI ANALYST',
      'SIGNALS',
      'BACKTEST',
      'SETTINGS',
    ];
    for (const tab of tabs) {
      expect(screen.getByRole('button', { name: tab })).toBeTruthy();
    }
    fireEvent.click(screen.getByRole('button', { name: 'SETTINGS' }));
    expect(screen.getByText(/SYSTEM CONTROL CENTER/i)).toBeTruthy();
  });
});
