import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { GoldCandlestickChart } from '../charts/GoldCandlestickChart';
import { QualityBadge } from '../components/QualityBadge';
import { terminalApi, formatTimestampInTz } from '../services/api';
import { useTerminalStore } from '../store/terminalStore';

const SYMBOLS: ('XAUUSD' | 'GC' | 'GLD' | 'DXY' | 'US10Y')[] = ['XAUUSD', 'GC', 'GLD', 'DXY', 'US10Y'];
const TIMEFRAMES: ('M1' | 'M5' | 'M15' | 'M30' | 'H1' | 'H4' | 'D1' | 'W1')[] = ['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1', 'W1'];

export const MarketPage: React.FC<{ supports?: number[]; resistances?: number[] }> = ({
  supports = [],
  resistances = [],
}) => {
  const { activeSymbol, activeTimeframe, setActiveSymbol, setActiveTimeframe, displayTimezone } = useTerminalStore();
  const [showEma, setShowEma] = useState(true);
  const [showCsv, setShowCsv] = useState(false);
  const [csvText, setCsvText] = useState('timestamp_utc,open,high,low,close,volume\n');
  const [csvResult, setCsvResult] = useState<string>('');

  const candlesQuery = useQuery({
    queryKey: ['candles', activeSymbol, activeTimeframe],
    queryFn: () => terminalApi.getCandles(activeSymbol, activeTimeframe, true),
  });

  const mt5Query = useQuery({
    queryKey: ['mt5-status'],
    queryFn: terminalApi.getMt5Status,
  });

  const pack = candlesQuery.data;
  const candles = pack?.candles || [];
  const lastBar = candles.length > 0 ? candles[candles.length - 1] : null;

  const handleImportCsv = async () => {
    try {
      const res = await terminalApi.importCandlesCsv({
        symbol: activeSymbol,
        timeframe: activeTimeframe,
        csv_text: csvText,
      });
      setCsvResult(`Imported ${res.inserted} bars cleanly. Errors: ${res.errors?.length || 0}`);
      candlesQuery.refetch();
    } catch (err: any) {
      setCsvResult(`Import failed: ${err.message}`);
    }
  };

  return (
    <div className="space-y-3">
      <div className="rounded border border-[#293548] bg-[#111823] p-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs font-bold text-[#E5EAF2]">INSTRUMENT:</span>
          {SYMBOLS.map((s) => (
            <button
              key={s}
              onClick={() => setActiveSymbol(s)}
              className={`px-2.5 py-1 rounded font-mono text-xs font-semibold border ${
                activeSymbol === s
                  ? 'bg-[#E5A83B]/15 text-[#E5A83B] border-[#E5A83B]/60'
                  : 'bg-[#090D13] text-[#91A0B5] border-[#293548] hover:text-[#E5EAF2]'
              }`}
            >
              {s}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {TIMEFRAMES.map((tf) => (
            <button
              key={tf}
              onClick={() => setActiveTimeframe(tf)}
              className={`px-2 py-1 rounded font-mono text-[11px] border ${
                activeTimeframe === tf
                  ? 'bg-[#172231] text-[#E5EAF2] border-[#E5A83B]'
                  : 'bg-[#090D13] text-[#91A0B5] border-[#293548]'
              }`}
            >
              {tf}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 font-mono text-xs">
          <label className="flex items-center gap-1.5 text-[#91A0B5] cursor-pointer">
            <input type="checkbox" checked={showEma} onChange={(e) => setShowEma(e.target.checked)} />
            EMA 20/50
          </label>
          <button
            onClick={() => setShowCsv((v) => !v)}
            className="px-2.5 py-1 rounded bg-[#172231] border border-[#293548] hover:border-[#E5A83B] text-[#E5EAF2] text-[11px]"
          >
            Import CSV
          </button>
          <button
            onClick={() => candlesQuery.refetch()}
            className="px-2.5 py-1 rounded bg-[#E5A83B] text-[#090D13] font-bold text-[11px]"
          >
            Reload Chart
          </button>
        </div>
      </div>

      {/* Strict Data Quality & Source Honesty Banner */}
      <div className="rounded border border-[#293548] bg-[#111823] px-3 py-2 flex flex-wrap items-center justify-between gap-2 font-mono text-[11px]">
        <div className="flex flex-wrap items-center gap-3">
          <QualityBadge status={pack?.data_quality_status || 'OFFLINE'} />
          <span className="text-[#91A0B5]">
            Type: <strong className="text-[#E5EAF2]">{pack?.instrument_type || '—'}</strong>
          </span>
          <span className="text-[#91A0B5]">
            Provider: <strong className="text-[#E5EAF2]">{pack?.provider_id || '—'}</strong>
          </span>
          <span className="text-[#91A0B5]">
            MT5 Bridge:{' '}
            <strong className={mt5Query.data?.connected ? 'text-[#16B981]' : 'text-[#91A0B5]'}>
              {mt5Query.data?.connected ? 'CONNECTED (READ-ONLY)' : 'OFFLINE (OPTIONAL)'}
            </strong>
          </span>
        </div>
        {lastBar && (
          <div className="text-[#E5EAF2] tabular-nums">
            Last Bar ({formatTimestampInTz(lastBar.timestamp_utc, displayTimezone)}): O {lastBar.open.toFixed(2)} · H{' '}
            {lastBar.high.toFixed(2)} · L {lastBar.low.toFixed(2)} · C {lastBar.close.toFixed(2)}
          </div>
        )}
      </div>

      {(pack?.limitations || []).length > 0 && (
        <div className="rounded border border-[#E6B84A]/30 bg-[#E6B84A]/10 px-3 py-2 font-mono text-[11px] text-[#E6B84A]">
          {pack.limitations.join(' | ')}
        </div>
      )}

      {showCsv && (
        <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-2">
          <div className="font-mono text-xs font-bold text-[#E5EAF2]">
            Manual CSV Import for {activeSymbol} ({activeTimeframe})
          </div>
          <textarea
            value={csvText}
            onChange={(e) => setCsvText(e.target.value)}
            rows={4}
            className="w-full rounded bg-[#090D13] border border-[#293548] p-2 font-mono text-xs text-[#E5EAF2]"
          />
          <div className="flex items-center gap-3">
            <button
              onClick={handleImportCsv}
              className="px-3 py-1 rounded bg-[#E5A83B] text-[#090D13] font-mono text-xs font-bold"
            >
              Import Validated Candles
            </button>
            {csvResult && <span className="font-mono text-xs text-[#91A0B5]">{csvResult}</span>}
          </div>
        </div>
      )}

      <div className="rounded border border-[#293548] bg-[#111823] p-3">
        <GoldCandlestickChart
          candles={candles}
          supports={supports}
          resistances={resistances}
          showEma={showEma}
          height={480}
        />
      </div>
    </div>
  );
};
