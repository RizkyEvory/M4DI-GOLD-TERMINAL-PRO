import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { QualityBadge } from '../components/QualityBadge';
import { formatTimestampInTz, terminalApi } from '../services/api';
import { useTerminalStore } from '../store/terminalStore';

export const RegimePage: React.FC<{ regime?: Record<string, any> }> = ({ regime }) => {
  return (
    <div className="space-y-3 font-mono">
      <div className="rounded border border-[#293548] bg-[#111823] p-4">
        <div className="text-xs text-[#91A0B5]">DETERMINISTIC MARKET REGIME ENGINE</div>
        <div className="mt-2 flex flex-wrap items-baseline gap-4">
          <span className="text-2xl font-bold text-[#E5A83B]">{regime?.primary_regime || 'UNKNOWN'}</span>
          <span className="text-sm text-[#E5EAF2] px-2 py-0.5 rounded bg-[#172231] border border-[#293548]">
            {regime?.volatility_regime || 'UNKNOWN'}
          </span>
          <span className="text-xs text-[#16B981]">
            Classification Strength: {regime?.confidence != null ? `${Math.round(regime.confidence * 100)}%` : '0%'}
          </span>
        </div>
        <div className="mt-2 text-[11px] text-[#91A0B5]">{regime?.disclaimer}</div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 text-xs">
        <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-2">
          <div className="font-bold text-[#E5EAF2]">EXPLICIT EVIDENCE</div>
          <ul className="list-disc pl-4 space-y-1 text-[11px] text-[#E5EAF2]">
            {(regime?.evidence || []).map((e: string, i: number) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
        <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-2">
          <div className="font-bold text-[#E5EAF2]">RULE THRESHOLDS</div>
          <div className="space-y-1 text-[11px]">
            {Object.entries(regime?.thresholds || {}).map(([k, v]) => (
              <div key={k} className="flex justify-between border-b border-[#172231] py-1">
                <span className="text-[#91A0B5]">{k}</span>
                <span className="text-[#E5A83B] font-bold">{String(v)}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-2">
          <div className="font-bold text-[#EF5350]">INVALIDATING CONDITIONS</div>
          <ul className="list-disc pl-4 space-y-1 text-[11px] text-[#E5EAF2]">
            {(regime?.invalidating_conditions || []).map((c: string, i: number) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
};

export const SignalsPage: React.FC<{ signal?: Record<string, any> }> = ({ signal }) => {
  const { displayTimezone } = useTerminalStore();
  const histQuery = useQuery({
    queryKey: ['signal-history'],
    queryFn: terminalApi.getSignalHistory,
  });

  const out = signal?.signal_output || 'NO_SIGNAL';
  const scen = signal?.scenario || {};
  const scores = signal?.scores || {};

  return (
    <div className="space-y-3 font-mono">
      <div className="rounded border border-[#E5A83B]/40 bg-[#172231] p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-[11px] text-[#E5A83B]">SIGNAL & RISK DECISION ENGINE (NON-REPAINTING CLOSED BAR)</div>
          <div className="mt-1 flex items-center gap-3">
            <span
              className={`text-2xl font-bold ${
                out === 'BULLISH' ? 'text-[#16B981]' : out === 'BEARISH' ? 'text-[#EF5350]' : 'text-[#E6B84A]'
              }`}
            >
              {out}
            </span>
            <QualityBadge status={signal?.data_quality || 'OFFLINE'} />
          </div>
          <div className="mt-1 text-[11px] text-[#91A0B5]">
            Directional Bias: <strong className="text-[#E5EAF2]">{signal?.directional_bias}</strong> · Setup:{' '}
            <strong className="text-[#E5EAF2]">{signal?.setup_status}</strong> · Entry Confirmed:{' '}
            <strong className="text-[#E5A83B]">{String(signal?.entry_confirmed ?? false)}</strong>
          </div>
        </div>

        <div className="grid grid-cols-4 gap-2 text-center text-xs">
          <div className="rounded bg-[#090D13] border border-[#293548] px-3 py-2">
            <div className="text-[10px] text-[#91A0B5]">FUND (40%)</div>
            <div className="font-bold text-[#E5EAF2]">{scores.fundamental ?? 0}</div>
          </div>
          <div className="rounded bg-[#090D13] border border-[#293548] px-3 py-2">
            <div className="text-[10px] text-[#91A0B5]">TECH (35%)</div>
            <div className="font-bold text-[#E5EAF2]">{scores.technical ?? 0}</div>
          </div>
          <div className="rounded bg-[#090D13] border border-[#293548] px-3 py-2">
            <div className="text-[10px] text-[#91A0B5]">QUANT (25%)</div>
            <div className="font-bold text-[#E5EAF2]">{scores.quantitative ?? 0}</div>
          </div>
          <div className="rounded bg-[#090D13] border border-[#E5A83B]/40 px-3 py-2">
            <div className="text-[10px] text-[#E5A83B]">WEIGHTED</div>
            <div className="font-bold text-[#E5A83B]">{scores.weighted_total ?? 0}</div>
          </div>
        </div>
      </div>

      {/* Scenario Parameters */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-2 text-xs">
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="text-[10px] text-[#91A0B5]">SCENARIO ENTRY</div>
          <div className="mt-1 text-base font-bold text-[#E5EAF2] tabular-nums">{scen.entry ?? 'WITHHELD'}</div>
        </div>
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="text-[10px] text-[#91A0B5]">STOP LOSS SCENARIO</div>
          <div className="mt-1 text-base font-bold text-[#EF5350] tabular-nums">{scen.stop_loss ?? '—'}</div>
        </div>
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="text-[10px] text-[#91A0B5]">TAKE PROFIT SCENARIO</div>
          <div className="mt-1 text-base font-bold text-[#16B981] tabular-nums">{scen.take_profit ?? '—'}</div>
        </div>
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="text-[10px] text-[#91A0B5]">RISK / REWARD</div>
          <div className="mt-1 text-base font-bold text-[#E5A83B] tabular-nums">
            {scen.risk_reward ? `1 : ${scen.risk_reward}` : '—'}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 text-xs">
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="font-bold text-[#16B981] mb-1">SUPPORTING EVIDENCE</div>
          <ul className="list-disc pl-4 space-y-1 text-[11px]">
            {(signal?.supporting_evidence || []).map((e: string, i: number) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="font-bold text-[#EF5350] mb-1">CONFLICTING / MISSING DATA</div>
          <ul className="list-disc pl-4 space-y-1 text-[11px]">
            {(signal?.conflicting_evidence || []).map((e: string, i: number) => (
              <li key={i}>{e}</li>
            ))}
            {(signal?.missing_data || []).map((m: string, i: number) => (
              <li key={`m${i}`} className="text-[#E6B84A]">
                Missing: {m}
              </li>
            ))}
          </ul>
        </div>
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="font-bold text-[#E5A83B] mb-1">INVALIDATION & SAFEGUARDS</div>
          <ul className="list-disc pl-4 space-y-1 text-[11px]">
            {(scen.invalidation || []).map((inv: string, i: number) => (
              <li key={i}>{inv}</li>
            ))}
          </ul>
          <div className="mt-2 text-[10px] text-[#91A0B5]">{signal?.weights_note}</div>
        </div>
      </div>

      <div className="rounded border border-[#293548] bg-[#111823] p-3 overflow-x-auto">
        <div className="text-xs font-bold text-[#E5EAF2] mb-2">REPRODUCIBLE SIGNAL HISTORY</div>
        <table className="w-full text-left text-[11px]">
          <thead className="text-[#91A0B5] border-b border-[#293548]">
            <tr>
              <th className="py-1.5 pr-3">Generated ({displayTimezone})</th>
              <th className="py-1.5 pr-3">Symbol / TF</th>
              <th className="py-1.5 pr-3">Output</th>
              <th className="py-1.5 pr-3">Score</th>
              <th className="py-1.5 pr-3">Conf</th>
              <th className="py-1.5 pr-3">Entry / SL / TP</th>
              <th className="py-1.5">Quality</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#172231]">
            {(histQuery.data?.signals || []).map((s: any) => (
              <tr key={s.id}>
                <td className="py-1.5 pr-3 text-[#91A0B5]">{formatTimestampInTz(s.created_at_utc, displayTimezone)}</td>
                <td className="py-1.5 pr-3 font-bold text-[#E5EAF2]">
                  {s.symbol} {s.timeframe}
                </td>
                <td className="py-1.5 pr-3 font-bold text-[#E5A83B]">{s.signal_output}</td>
                <td className="py-1.5 pr-3">{s.total_score}</td>
                <td className="py-1.5 pr-3">{Math.round((s.confidence || 0) * 100)}%</td>
                <td className="py-1.5 pr-3 tabular-nums">
                  {s.entry_price ?? '—'} / {s.stop_loss ?? '—'} / {s.take_profit ?? '—'}
                </td>
                <td className="py-1.5">
                  <QualityBadge status={s.data_quality_status} compact />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
