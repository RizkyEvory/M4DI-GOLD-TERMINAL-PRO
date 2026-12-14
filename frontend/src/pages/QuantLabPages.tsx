import React from 'react';
import { PlotlyChart } from '../charts/PlotlyChart';
import { formatTimestampInTz } from '../services/api';
import { useTerminalStore } from '../store/terminalStore';

export const TechnicalPage: React.FC<{ technical?: Record<string, any> }> = ({ technical }) => {
  const { displayTimezone } = useTerminalStore();

  if (!technical || technical.status !== 'OK') {
    return (
      <div className="rounded border border-[#293548] bg-[#111823] p-6 font-mono text-xs text-[#E6B84A]">
        Technical Laboratory: {technical?.status || 'OFFLINE'} ({technical?.bar_count ?? 0} bars loaded; min 30 closed bars required).
      </div>
    );
  }

  const emas = technical.emas || {};
  const struct = technical.structure || {};

  return (
    <div className="space-y-3 font-mono">
      <div className="rounded border border-[#293548] bg-[#111823] p-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xs font-bold text-[#E5EAF2]">TECHNICAL LABORATORY (CLOSED-BAR NON-REPAINTING)</h2>
          <p className="text-[11px] text-[#91A0B5]">
            Confirmed Bar: {formatTimestampInTz(technical.confirmed_bar_timestamp_utc, displayTimezone)} · Total Closed Bars:{' '}
            {technical.closed_bar_count}
          </p>
        </div>
        <div className="text-xs">
          Bias:{' '}
          <strong
            className={
              technical.technical_bias === 'BULLISH'
                ? 'text-[#16B981]'
                : technical.technical_bias === 'BEARISH'
                  ? 'text-[#EF5350]'
                  : 'text-[#E6B84A]'
            }
          >
            {technical.technical_bias} ({technical.technical_score})
          </strong>
        </div>
      </div>

      {technical.provisional_intrabar && (
        <div className="rounded border border-[#E6B84A]/30 bg-[#E6B84A]/10 px-3 py-2 text-[11px] text-[#E6B84A]">
          PROVISIONAL INTRABAR ISOLATED: Unclosed candle Close={technical.provisional_intrabar.close} is excluded from confirmed BOS/CHoCH & EMA metrics.
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-6 gap-2 text-xs">
        {[
          { k: 'LAST CLOSE', v: technical.last_close },
          { k: 'EMA 20', v: emas.ema_20 },
          { k: 'EMA 50', v: emas.ema_50 },
          { k: 'EMA 100', v: emas.ema_100 ?? 'N/A (<100 bars)' },
          { k: 'EMA 200', v: emas.ema_200 ?? 'N/A (<200 bars)' },
          { k: 'ATR (14)', v: technical.atr_14 },
        ].map((item) => (
          <div key={item.k} className="rounded border border-[#293548] bg-[#111823] p-2.5">
            <div className="text-[10px] text-[#91A0B5]">{item.k}</div>
            <div className="mt-1 text-sm font-bold text-[#E5EAF2] tabular-nums">{item.v}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 text-xs">
        <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-2">
          <div className="font-bold text-[#E5EAF2]">STRUCTURE & BREAKOUT</div>
          <div className="text-[11px] text-[#91A0B5]">
            Structure Trend: <strong className="text-[#E5A83B]">{struct.trend}</strong>
          </div>
          <div className="text-[11px] text-[#91A0B5]">
            Active Swing High / Low:{' '}
            <strong className="text-[#E5EAF2]">
              {struct.active_swing_high ?? '—'} / {struct.active_swing_low ?? '—'}
            </strong>
          </div>
          <div className="text-[11px] text-[#91A0B5]">
            Breakout State: <strong className="text-[#E5EAF2]">{technical.breakout_state}</strong>
          </div>
          <div className="text-[11px] text-[#91A0B5]">
            Range Compression: <strong className="text-[#E5EAF2]">{technical.range_width_atr} ATR</strong> (Ranging:{' '}
            {String(technical.is_ranging)})
          </div>
          <div className="text-[11px] text-[#91A0B5]">
            Momentum Norm: <strong className="text-[#E5EAF2]">{technical.momentum_normalized}</strong>
          </div>
        </div>

        <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-2">
          <div className="font-bold text-[#E5EAF2]">CONFIRMED BOS / CHoCH EVENTS</div>
          <div className="space-y-1 max-h-48 overflow-y-auto text-[11px]">
            {(struct.recent_events || []).map((ev: any, idx: number) => (
              <div key={idx} className="flex items-center justify-between border-b border-[#172231] py-1">
                <span className={String(ev.type).includes('BULL') ? 'text-[#16B981]' : 'text-[#EF5350]'}>{ev.type}</span>
                <span className="text-[#E5EAF2] tabular-nums">{ev.level}</span>
                <span className="text-[#91A0B5]">{formatTimestampInTz(ev.timestamp_utc, displayTimezone)}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-2">
          <div className="font-bold text-[#E5EAF2]">SUPPORT / RESISTANCE & VOLUME</div>
          <div className="text-[11px] text-[#EF5350]">
            Resistance: {(technical.resistance_levels || []).join(', ') || '—'}
          </div>
          <div className="text-[11px] text-[#16B981]">
            Support: {(technical.support_levels || []).join(', ') || '—'}
          </div>
          <div className="text-[11px] text-[#91A0B5] pt-2">
            Volume Stats:{' '}
            {technical.volume_stats?.available
              ? `Last=${technical.volume_stats.last_volume}, Avg20=${technical.volume_stats.avg_volume_20}, rVol=${technical.volume_stats.relative_volume}`
              : technical.volume_stats?.reason}
          </div>
        </div>
      </div>
    </div>
  );
};

export const QuantPage: React.FC<{ quant?: Record<string, any> }> = ({ quant }) => {
  if (!quant || quant.status !== 'OK') {
    return (
      <div className="rounded border border-[#293548] bg-[#111823] p-6 font-mono text-xs text-[#E6B84A]">
        Quantitative Analytics: {quant?.status || 'OFFLINE'} (n={quant?.sample_size ?? 0} bars).
      </div>
    );
  }

  const dist = quant.distribution || {};
  const hist: any[] = dist.histogram || [];
  const dxyCorr = quant.correlations?.gold_vs_dxy || {};
  const us10yCorr = quant.correlations?.gold_vs_us10y || {};
  const rollSeries: any[] = dxyCorr.rolling_series || [];

  return (
    <div className="space-y-3 font-mono">
      <div className="rounded border border-[#293548] bg-[#111823] p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
        <div>
          <h2 className="font-bold text-[#E5EAF2]">QUANTITATIVE ANALYTICS ENGINE (SYNCHRONIZED TIMESTAMPS)</h2>
          <p className="text-[11px] text-[#91A0B5]">
            Sample Size: n={quant.sample_size} closed bars · Skew={dist.skewness} · Kurtosis={dist.kurtosis} · Latest Z=
            {dist.latest_z_score}
          </p>
        </div>
        <div>
          Quant Bias: <strong className="text-[#E5A83B]">{quant.quant_bias} ({quant.quant_score})</strong>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-2 text-xs">
        {[
          { k: 'ROLLING VOL (20)', v: `${quant.current_rolling_vol_pct}%` },
          { k: 'HIST VOLATILITY', v: `${quant.historical_vol_pct}%` },
          { k: 'VOL PERCENTILE', v: `${quant.volatility_percentile}%` },
          { k: 'MAX DRAWDOWN', v: `${quant.max_drawdown_pct}%` },
          { k: 'GOLD vs DXY (r / ρ)', v: dxyCorr.available ? `${dxyCorr.pearson} / ${dxyCorr.spearman}` : 'INSUFF SYNC' },
        ].map((m) => (
          <div key={m.k} className="rounded border border-[#293548] bg-[#111823] p-2.5">
            <div className="text-[10px] text-[#91A0B5]">{m.k}</div>
            <div className="mt-1 text-sm font-bold text-[#E5EAF2] tabular-nums">{m.v}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="text-xs font-bold text-[#E5EAF2] mb-2">RETURN DISTRIBUTION HISTOGRAM (%)</div>
          <PlotlyChart
            data={[
              {
                x: hist.map((b) => `${b.bin_start}%`),
                y: hist.map((b) => b.count),
                type: 'bar',
                marker: { color: '#E5A83B' },
              },
            ]}
            height={270}
          />
        </div>

        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="text-xs font-bold text-[#E5EAF2] mb-2">
            ROLLING CORRELATION (GOLD vs DXY, n={dxyCorr.sample_size || 0}, p={dxyCorr.pearson_pvalue ?? '—'})
          </div>
          <PlotlyChart
            data={[
              {
                x: rollSeries.map((r) => r.timestamp_utc),
                y: rollSeries.map((r) => r.value),
                type: 'scatter',
                mode: 'lines',
                line: { color: '#16B981', width: 2 },
              },
            ]}
            height={270}
          />
          {dxyCorr.limitation && <div className="mt-1 text-[10px] text-[#E6B84A]">{dxyCorr.limitation}</div>}
          <div className="mt-1 text-[10px] text-[#91A0B5]">
            Gold vs US10Y: r={us10yCorr.pearson ?? '—'}, ρ={us10yCorr.spearman ?? '—'} (n={us10yCorr.sample_size ?? 0})
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3 text-xs">
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="font-bold text-[#E5EAF2] mb-1">ANOMALY DETECTION (|Z| ≥ 2.5)</div>
          {(quant.anomalies || []).length === 0 ? (
            <div className="text-[11px] text-[#91A0B5]">No extreme Z-score anomalies in current window.</div>
          ) : (
            quant.anomalies.map((a: any, i: number) => (
              <div key={i} className="flex justify-between border-b border-[#172231] py-1 text-[11px]">
                <span className="text-[#91A0B5]">{a.timestamp_utc}</span>
                <span className={a.return_pct >= 0 ? 'text-[#16B981]' : 'text-[#EF5350]'}>{a.return_pct}%</span>
                <span className="text-[#E5A83B]">Z = {a.z_score}</span>
              </div>
            ))
          )}
        </div>

        <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-1 text-[11px]">
          <div className="font-bold text-[#E5EAF2] text-xs mb-1">MARKET REACTION STUDY (POST SHOCK |Z| ≥ 1.8)</div>
          <div className="text-[#91A0B5]">
            Positive Shock Events: <strong className="text-[#E5EAF2]">{quant.reaction_study?.after_positive_shock_count}</strong> · Next-Bar Avg:{' '}
            <strong className="text-[#16B981]">{quant.reaction_study?.after_positive_shock_avg_next_pct ?? '—'}%</strong>
          </div>
          <div className="text-[#91A0B5]">
            Negative Shock Events: <strong className="text-[#E5EAF2]">{quant.reaction_study?.after_negative_shock_count}</strong> · Next-Bar Avg:{' '}
            <strong className="text-[#EF5350]">{quant.reaction_study?.after_negative_shock_avg_next_pct ?? '—'}%</strong>
          </div>
        </div>
      </div>
    </div>
  );
};
