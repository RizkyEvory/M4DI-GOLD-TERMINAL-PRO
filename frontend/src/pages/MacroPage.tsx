import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { PlotlyChart } from '../charts/PlotlyChart';
import { QualityBadge } from '../components/QualityBadge';
import { terminalApi } from '../services/api';

const SERIES_IDS = [
  'DFII10',
  'DGS10',
  'T10YIE',
  'CPIAUCSL',
  'CPILFESL',
  'PCEPI',
  'PCEPILFE',
  'FEDFUNDS',
  'UNRATE',
  'PAYEMS',
];

export const MacroPage: React.FC<{ fundamental?: Record<string, any> }> = ({ fundamental }) => {
  const [selectedId, setSelectedId] = useState<string>('DFII10');
  const macroQuery = useQuery({
    queryKey: ['macro-all'],
    queryFn: () => terminalApi.getMacro(true),
  });

  const seriesMap = macroQuery.data?.series || {};
  const statuses = macroQuery.data?.statuses || {};
  const selectedObs: any[] = seriesMap[selectedId] || [];

  const plotData = [
    {
      x: selectedObs.map((o) => o.observation_date),
      y: selectedObs.map((o) => o.value),
      type: 'scatter',
      mode: 'lines',
      line: { color: '#E5A83B', width: 2 },
      name: selectedId,
    },
  ];

  return (
    <div className="space-y-3">
      <div className="rounded border border-[#293548] bg-[#111823] p-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-mono text-xs font-bold text-[#E5EAF2]">MACROECONOMIC INTELLIGENCE (FRED OFFICIAL DATA)</h2>
          <p className="font-mono text-[11px] text-[#91A0B5]">
            Nominal vs Real Yield Spread:{' '}
            <strong className="text-[#E5A83B]">
              {fundamental?.nominal_vs_real_spread != null ? `${fundamental.nominal_vs_real_spread}%` : 'Sync DGS10 & DFII10'}
            </strong>{' '}
            · Fundamental Bias:{' '}
            <strong className="text-[#E5EAF2]">{fundamental?.fundamental_bias || 'NEUTRAL'}</strong>
          </p>
        </div>
        <button
          onClick={() => macroQuery.refetch()}
          className="px-3 py-1 rounded bg-[#E5A83B] text-[#090D13] font-mono text-xs font-bold"
        >
          Sync All 10 FRED Series
        </button>
      </div>

      {/* Series Summary Grid */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
        {SERIES_IDS.map((sid) => {
          const rows: any[] = seriesMap[sid] || [];
          const latest = rows[rows.length - 1];
          const prev = rows.length >= 2 ? rows[rows.length - 2] : null;
          const delta = latest && prev ? latest.value - prev.value : null;
          const active = selectedId === sid;
          return (
            <button
              key={sid}
              onClick={() => setSelectedId(sid)}
              className={`text-left rounded border p-2.5 transition-colors ${
                active ? 'border-[#E5A83B] bg-[#172231]' : 'border-[#293548] bg-[#111823] hover:border-[#E5A83B]/50'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-bold text-[#E5EAF2]">{sid}</span>
                <QualityBadge status={statuses[sid] || 'OFFLINE'} compact />
              </div>
              <div className="mt-1 font-mono text-base font-bold text-[#E5A83B] tabular-nums">
                {latest ? Number(latest.value).toFixed(2) : '—'}
              </div>
              <div className="font-mono text-[10px] text-[#91A0B5] truncate">
                {latest?.observation_date || 'No obs'} {delta != null ? `(${delta >= 0 ? '+' : ''}${delta.toFixed(2)})` : ''}
              </div>
            </button>
          );
        })}
      </div>

      {/* Historical Series Plot + Interpretation */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        <div className="lg:col-span-2 rounded border border-[#293548] bg-[#111823] p-3">
          <div className="font-mono text-xs font-bold text-[#E5EAF2] mb-2">
            {selectedId} — {selectedObs[0]?.title || 'Historical Observations'} ({selectedObs[0]?.units || ''})
          </div>
          <PlotlyChart
            data={plotData}
            layout={{ title: { text: `${selectedId} Historical Series (Actual Observations Only)`, font: { size: 11, color: '#E5EAF2' } } }}
            height={300}
          />
          <div className="mt-2 font-mono text-[10px] text-[#91A0B5]">
            Observation Date: {selectedObs[selectedObs.length - 1]?.observation_date || '—'} · Release Date Metadata:{' '}
            {selectedObs[selectedObs.length - 1]?.release_date || 'Public CSV mode (set FRED_API_KEY for release dates)'}
          </div>
        </div>

        <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-2">
          <div className="font-mono text-xs font-bold text-[#E5EAF2]">EXPLAINABLE MACRO EVIDENCE</div>
          <div className="font-mono text-[11px] text-[#16B981]">SUPPORTING BULLISH GOLD:</div>
          <ul className="list-disc pl-4 space-y-1 font-mono text-[11px] text-[#E5EAF2]">
            {(fundamental?.supporting_evidence || []).map((s: string, i: number) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
          <div className="font-mono text-[11px] text-[#EF5350] pt-1">CONTRADICTING / HEADWINDS:</div>
          <ul className="list-disc pl-4 space-y-1 font-mono text-[11px] text-[#E5EAF2]">
            {(fundamental?.conflicting_evidence || []).map((s: string, i: number) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
          {(fundamental?.missing_data || []).length > 0 && (
            <div className="rounded bg-[#090D13] border border-[#293548] p-2 font-mono text-[10px] text-[#E6B84A]">
              Missing inputs: {fundamental?.missing_data.join(', ')}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
