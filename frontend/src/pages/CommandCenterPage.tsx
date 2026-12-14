import React from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { useTerminalStore } from '../store/terminalStore';
import { formatTimestampInTz } from '../services/api';
import type { CommandCenterResponse } from '../types/terminal';
import { QualityBadge } from '../components/QualityBadge';

interface Props {
  data?: CommandCenterResponse;
  isLoading: boolean;
}

const WIDGETS = [
  { id: 'quotes', label: 'Market Quotes & Yields' },
  { id: 'biases', label: 'Engine Biases & Outlook' },
  { id: 'providers', label: 'Data Quality & Session' },
  { id: 'news_cal', label: 'Latest News & Calendar' },
];

export const CommandCenterPage: React.FC<Props> = ({ data, isLoading }) => {
  const { displayTimezone, hiddenWidgets, toggleWidget, setActiveModule } = useTerminalStore();

  const xau = data?.quotes?.XAUUSD;
  const gc = data?.quotes?.GC;
  const dxy = data?.quotes?.DXY;
  const us10y = data?.quotes?.US10Y;

  const realYieldFactor = (data?.fundamental?.factors || []).find((f: any) =>
    String(f.factor || '').includes('DFII10')
  );

  const signal = data?.signal;
  const sigOut = signal?.signal_output || 'NO_SIGNAL';
  const sigColor =
    sigOut === 'BULLISH'
      ? 'text-[#16B981]'
      : sigOut === 'BEARISH'
        ? 'text-[#EF5350]'
        : 'text-[#E6B84A]';

  // Compute active NY/London/Asia market session deterministically
  const utcHr = new Date().getUTCHours();
  const marketSession =
    utcHr >= 13 && utcHr < 21
      ? 'NEW YORK SESSION'
      : utcHr >= 7 && utcHr < 16
        ? 'LONDON SESSION'
        : utcHr >= 0 && utcHr < 9
          ? 'ASIA / TOKYO SESSION'
          : 'SYDNEY / ROLLOVER';

  return (
    <div className="space-y-3">
      {/* Modular Widget Customizer Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#293548] bg-[#111823] px-3 py-2">
        <div className="font-mono text-xs text-[#E5EAF2] font-bold">
          COMMAND CENTER <span className="text-[#91A0B5] font-normal">· Modular Overview ({data?.symbol || 'GC'} {data?.timeframe || 'D1'})</span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {WIDGETS.map((w) => {
            const hidden = hiddenWidgets.includes(w.id);
            return (
              <button
                key={w.id}
                onClick={() => toggleWidget(w.id)}
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-mono ${
                  hidden
                    ? 'border-[#293548] text-[#91A0B5] bg-[#090D13]'
                    : 'border-[#E5A83B]/40 text-[#E5A83B] bg-[#E5A83B]/10'
                }`}
              >
                {hidden ? <EyeOff className="h-3 w-3" /> : <Eye className="h-3 w-3" />}
                {w.label}
              </button>
            );
          })}
        </div>
      </div>

      {isLoading && !data && (
        <div className="rounded border border-[#293548] bg-[#111823] p-6 text-center font-mono text-xs text-[#91A0B5]">
          Loading institutional telemetry & normalizing backend engines...
        </div>
      )}

      {/* Widget 1: Market Quotes & Yields */}
      {!hiddenWidgets.includes('quotes') && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-3">
          {[
            { title: 'XAUUSD SPOT', item: xau, note: 'Spot Gold (OTC)' },
            { title: 'COMEX GOLD (GC)', item: gc, note: 'Gold Futures (Distinct from Spot)' },
            { title: 'US DOLLAR INDEX (DXY)', item: dxy, note: 'USD Strength Benchmark' },
            { title: 'US 10Y NOMINAL YIELD', item: us10y, note: 'Nominal Benchmark (^TNX / DGS10)' },
          ].map(({ title, item, note }) => (
            <div key={title} className="rounded border border-[#293548] bg-[#111823] p-3">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[11px] font-semibold text-[#91A0B5]">{title}</span>
                <QualityBadge status={item?.data_quality_status || 'OFFLINE'} compact />
              </div>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="font-mono text-xl font-bold text-[#E5EAF2] tabular-nums">
                  {item?.price != null ? item.price.toFixed(title.includes('YIELD') ? 3 : 2) : 'OFFLINE'}
                </span>
                {item?.daily_change_pct != null && (
                  <span
                    className={`font-mono text-xs font-semibold tabular-nums ${
                      item.daily_change_pct >= 0 ? 'text-[#16B981]' : 'text-[#EF5350]'
                    }`}
                  >
                    {item.daily_change_pct >= 0 ? '+' : ''}
                    {item.daily_change_pct.toFixed(2)}%
                  </span>
                )}
              </div>
              <div className="mt-1.5 text-[10px] font-mono text-[#91A0B5] truncate">
                {item?.provider_id || 'no-provider'} · {note}
              </div>
              <div className="text-[10px] font-mono text-[#91A0B5]/80">
                Upd: {formatTimestampInTz(item?.timestamp_utc, displayTimezone)}
              </div>
            </div>
          ))}

          {/* Real Yield (DFII10) Card */}
          <div className="rounded border border-[#293548] bg-[#111823] p-3">
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] font-semibold text-[#91A0B5]">US 10Y REAL YIELD</span>
              <QualityBadge status={realYieldFactor ? 'LIVE' : 'OFFLINE'} compact />
            </div>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="font-mono text-xl font-bold text-[#E5EAF2] tabular-nums">
                {realYieldFactor?.value != null ? `${Number(realYieldFactor.value).toFixed(2)}%` : 'NO DATA'}
              </span>
              {realYieldFactor?.delta != null && (
                <span className="font-mono text-xs text-[#E6B84A] tabular-nums">
                  Δ {Number(realYieldFactor.delta) >= 0 ? '+' : ''}
                  {Number(realYieldFactor.delta).toFixed(2)}%
                </span>
              )}
            </div>
            <div className="mt-1.5 text-[10px] font-mono text-[#91A0B5]">FRED DFII10 (Inflation-Indexed)</div>
            <div className="text-[10px] font-mono text-[#91A0B5]/80">Obs: {realYieldFactor?.date || 'Sync Macro'}</div>
          </div>
        </div>
      )}

      {/* Widget 2: Fundamental, Technical, Quantitative Biases + Overall Signal Outlook */}
      {!hiddenWidgets.includes('biases') && (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-3">
          {[
            {
              title: 'FUNDAMENTAL BIAS (40%)',
              bias: data?.fundamental?.fundamental_bias || 'NEUTRAL',
              score: data?.fundamental?.normalized_score,
              sub: `Completeness: ${Math.round((data?.fundamental?.completeness_ratio || 0) * 100)}%`,
              mod: 'MACRO' as const,
            },
            {
              title: 'TECHNICAL BIAS (35%)',
              bias: data?.technical?.technical_bias || 'NEUTRAL',
              score: data?.technical?.technical_score,
              sub: `Struct: ${data?.technical?.structure?.trend || 'N/A'} | ATR: ${data?.technical?.atr_14 ?? 'N/A'}`,
              mod: 'TECHNICAL' as const,
            },
            {
              title: 'QUANTITATIVE BIAS (25%)',
              bias: data?.quant?.quant_bias || 'NEUTRAL',
              score: data?.quant?.quant_score,
              sub: `Vol Pct: ${data?.quant?.volatility_percentile ?? 'N/A'}% | n=${data?.quant?.sample_size ?? 0}`,
              mod: 'QUANT' as const,
            },
          ].map((c) => {
            const clr =
              c.bias === 'BULLISH' ? 'text-[#16B981]' : c.bias === 'BEARISH' ? 'text-[#EF5350]' : 'text-[#E6B84A]';
            return (
              <div
                key={c.title}
                onClick={() => setActiveModule(c.mod)}
                className="cursor-pointer rounded border border-[#293548] hover:border-[#E5A83B]/50 bg-[#111823] p-3 transition-colors"
              >
                <div className="font-mono text-[11px] text-[#91A0B5]">{c.title}</div>
                <div className="mt-1.5 flex items-baseline justify-between">
                  <span className={`font-mono text-lg font-bold ${clr}`}>{c.bias}</span>
                  <span className="font-mono text-xs text-[#E5EAF2] tabular-nums">
                    Score: {c.score != null ? Number(c.score).toFixed(1) : '—'}
                  </span>
                </div>
                <div className="mt-1 font-mono text-[11px] text-[#91A0B5]">{c.sub}</div>
              </div>
            );
          })}

          <div
            onClick={() => setActiveModule('SIGNALS')}
            className="cursor-pointer rounded border border-[#E5A83B]/40 bg-[#172231] p-3"
          >
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] font-bold text-[#E5A83B]">OVERALL MARKET OUTLOOK</span>
              <QualityBadge status={signal?.data_quality || 'OFFLINE'} compact />
            </div>
            <div className="mt-1.5 flex items-baseline justify-between">
              <span className={`font-mono text-lg font-bold ${sigColor}`}>{sigOut}</span>
              <span className="font-mono text-xs text-[#E5EAF2] tabular-nums">
                Conf: {signal?.confidence != null ? `${Math.round(signal.confidence * 100)}%` : '0%'}
              </span>
            </div>
            <div className="mt-1 font-mono text-[11px] text-[#91A0B5] truncate">
              Regime: {data?.regime?.primary_regime || 'UNKNOWN'} · {signal?.setup_status || 'BLOCKED'}
            </div>
          </div>
        </div>
      )}

      {/* Widget 3: Session & Provider Integrity Summary */}
      {!hiddenWidgets.includes('providers') && (
        <div className="rounded border border-[#293548] bg-[#111823] p-3 flex flex-wrap items-center justify-between gap-3 font-mono text-xs">
          <div>
            <span className="text-[#91A0B5]">ACTIVE SESSION: </span>
            <span className="text-[#E5A83B] font-bold">{marketSession}</span>
          </div>
          <div>
            <span className="text-[#91A0B5]">CHART FEED: </span>
            <span className="text-[#E5EAF2] font-semibold">
              {data?.candles_meta?.provider_id || '—'} ({data?.candles_meta?.instrument_type || '—'})
            </span>
          </div>
          <div>
            <span className="text-[#91A0B5]">CLOSED BARS: </span>
            <span className="text-[#E5EAF2]">{data?.technical?.closed_bar_count ?? 0}</span>
          </div>
          <div>
            <span className="text-[#91A0B5]">LAST VERIFIED BAR: </span>
            <span className="text-[#E5EAF2]">
              {formatTimestampInTz(data?.technical?.confirmed_bar_timestamp_utc, displayTimezone)}
            </span>
          </div>
        </div>
      )}

      {/* Widget 4: Latest News & Upcoming Economic Events */}
      {!hiddenWidgets.includes('news_cal') && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
          <div className="rounded border border-[#293548] bg-[#111823] p-3">
            <div className="flex items-center justify-between mb-2">
              <h3 className="font-mono text-xs font-bold text-[#E5EAF2]">LATEST VERIFIED FINANCIAL NEWS (RSS)</h3>
              <button
                onClick={() => setActiveModule('NEWS')}
                className="font-mono text-[11px] text-[#E5A83B] hover:underline"
              >
                Open News Intel →
              </button>
            </div>
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {(data?.latest_news || []).length === 0 ? (
                <div className="text-xs font-mono text-[#91A0B5]">No RSS headlines synced yet. Click SYNC LIVE.</div>
              ) : (
                data?.latest_news.map((n) => (
                  <div key={n.id} className="rounded bg-[#090D13] border border-[#293548] p-2">
                    <div className="flex items-center justify-between text-[10px] font-mono text-[#91A0B5]">
                      <span className="text-[#E5A83B]">
                        {n.publisher} · {n.category}
                      </span>
                      <span>{formatTimestampInTz(n.published_utc, displayTimezone)}</span>
                    </div>
                    <a
                      href={n.url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-0.5 block text-xs text-[#E5EAF2] hover:text-[#E5A83B] font-medium"
                    >
                      {n.title}
                    </a>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="rounded border border-[#293548] bg-[#111823] p-3">
            <div className="flex items-center justify-between mb-2">
              <h3 className="font-mono text-xs font-bold text-[#E5EAF2]">UPCOMING ECONOMIC RELEASES</h3>
              <button
                onClick={() => setActiveModule('CALENDAR')}
                className="font-mono text-[11px] text-[#E5A83B] hover:underline"
              >
                Open Calendar →
              </button>
            </div>
            <div className="overflow-x-auto max-h-64 overflow-y-auto">
              <table className="w-full text-left font-mono text-[11px]">
                <thead className="text-[#91A0B5] border-b border-[#293548]">
                  <tr>
                    <th className="py-1 pr-2">Time ({displayTimezone})</th>
                    <th className="py-1 pr-2">CCY</th>
                    <th className="py-1 pr-2">Event</th>
                    <th className="py-1 pr-2">Impact</th>
                    <th className="py-1">Forecast</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#172231]">
                  {(data?.upcoming_events || []).map((ev) => (
                    <tr key={ev.id}>
                      <td className="py-1.5 pr-2 text-[#91A0B5] whitespace-nowrap">
                        {formatTimestampInTz(ev.scheduled_utc, displayTimezone)}
                      </td>
                      <td className="py-1.5 pr-2 font-bold text-[#E5EAF2]">{ev.currency}</td>
                      <td className="py-1.5 pr-2 text-[#E5EAF2]">{ev.event_name}</td>
                      <td className="py-1.5 pr-2">
                        <span
                          className={`px-1.5 py-0.5 rounded text-[10px] ${
                            ev.impact_level === 'HIGH'
                              ? 'bg-[#EF5350]/20 text-[#EF5350]'
                              : 'bg-[#E6B84A]/20 text-[#E6B84A]'
                          }`}
                        >
                          {ev.impact_level}
                        </span>
                      </td>
                      <td className="py-1.5 text-[#91A0B5]">{ev.forecast ?? '— (Not Fabricated)'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
