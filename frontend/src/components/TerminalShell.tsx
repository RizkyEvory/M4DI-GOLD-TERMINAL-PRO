import React, { useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  Bot,
  Calendar,
  CandlestickChart,
  Command,
  Compass,
  FlaskConical,
  Globe,
  Newspaper,
  Radar,
  Settings,
  ShieldAlert,
} from 'lucide-react';
import { useTerminalStore } from '../store/terminalStore';
import type { ModuleId, QuoteItem } from '../types/terminal';
import { QualityBadge } from './QualityBadge';

const NAV_ITEMS: { id: ModuleId; icon: React.FC<{ className?: string }> }[] = [
  { id: 'COMMAND CENTER', icon: Command },
  { id: 'MARKET', icon: CandlestickChart },
  { id: 'MACRO', icon: Globe },
  { id: 'CALENDAR', icon: Calendar },
  { id: 'NEWS', icon: Newspaper },
  { id: 'TECHNICAL', icon: Activity },
  { id: 'QUANT', icon: BarChart3 },
  { id: 'REGIME', icon: Compass },
  { id: 'AI ANALYST', icon: Bot },
  { id: 'SIGNALS', icon: Radar },
  { id: 'BACKTEST', icon: FlaskConical },
  { id: 'SETTINGS', icon: Settings },
];

interface Props {
  quotes?: Record<string, QuoteItem>;
  wsConnected: boolean;
  onRefreshAll: () => void;
  isRefreshing: boolean;
  children: React.ReactNode;
}

export const TerminalShell: React.FC<Props> = ({
  quotes,
  wsConnected,
  onRefreshAll,
  isRefreshing,
  children,
}) => {
  const { activeModule, setActiveModule, displayTimezone } = useTerminalStore();
  const [clock, setClock] = useState<string>('');

  useEffect(() => {
    const updateClock = () => {
      try {
        setClock(
          new Intl.DateTimeFormat('en-GB', {
            timeZone: displayTimezone,
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hour12: false,
          }).format(new Date())
        );
      } catch {
        setClock(new Date().toISOString().slice(11, 19));
      }
    };
    updateClock();
    const t = setInterval(updateClock, 1000);
    return () => clearInterval(t);
  }, [displayTimezone]);

  const tickerKeys: ('XAUUSD' | 'GC' | 'DXY' | 'US10Y')[] = ['XAUUSD', 'GC', 'DXY', 'US10Y'];

  return (
    <div className="min-h-screen flex flex-col bg-[#090D13] text-[#E5EAF2]">
      {/* Top Institutional Status Bar */}
      <header className="sticky top-0 z-30 border-b border-[#293548] bg-[#111823]/95 backdrop-blur px-3 py-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <div className="h-7 w-7 rounded bg-[#E5A83B]/15 border border-[#E5A83B]/50 flex items-center justify-center font-mono text-xs font-bold text-[#E5A83B]">
                Au
              </div>
              <div>
                <div className="font-mono text-xs font-bold tracking-wider text-[#E5EAF2]">
                  M4DI~UciH4 <span className="text-[#E5A83B]">GOLD TERMINAL PRO</span>
                </div>
                <div className="text-[10px] font-mono text-[#91A0B5]">
                  v1.0.0 · ANALYTICAL DECISION SUPPORT ONLY (NO LIVE EXECUTION)
                </div>
              </div>
            </div>
          </div>

          {/* Live Ticker Strip */}
          <div className="flex flex-wrap items-center gap-2">
            {tickerKeys.map((sym) => {
              const q = quotes?.[sym];
              const chg = q?.daily_change_pct;
              return (
                <div
                  key={sym}
                  className="flex items-center gap-2 rounded bg-[#172231] border border-[#293548] px-2.5 py-1 text-xs font-mono"
                >
                  <span className="text-[#91A0B5] font-semibold">{sym}</span>
                  <span className="text-[#E5EAF2] font-bold tabular-nums">
                    {q?.price != null ? q.price.toFixed(sym === 'US10Y' ? 3 : 2) : 'OFFLINE'}
                  </span>
                  {chg != null && (
                    <span className={`tabular-nums text-[11px] ${chg >= 0 ? 'text-[#16B981]' : 'text-[#EF5350]'}`}>
                      {chg >= 0 ? '+' : ''}
                      {chg.toFixed(2)}%
                    </span>
                  )}
                  <QualityBadge status={q?.data_quality_status || 'OFFLINE'} compact />
                </div>
              );
            })}
          </div>

          {/* Right Utilities */}
          <div className="flex items-center gap-2 text-xs font-mono">
            <span
              className={`px-2 py-1 rounded border text-[11px] ${
                wsConnected
                  ? 'border-[#16B981]/40 bg-[#16B981]/10 text-[#16B981]'
                  : 'border-[#E6B84A]/40 bg-[#E6B84A]/10 text-[#E6B84A]'
              }`}
            >
              WS: {wsConnected ? 'CONNECTED' : 'POLLING'}
            </span>
            <span className="px-2 py-1 rounded bg-[#172231] border border-[#293548] text-[#91A0B5] tabular-nums">
              {clock} {displayTimezone}
            </span>
            <button
              onClick={onRefreshAll}
              disabled={isRefreshing}
              className="px-2.5 py-1 rounded bg-[#E5A83B] hover:bg-[#e5b85c] disabled:opacity-50 text-[#090D13] font-bold text-[11px] transition-colors"
            >
              {isRefreshing ? 'SYNCING...' : 'SYNC LIVE'}
            </button>
          </div>
        </div>

        {/* 12-Module Primary Navigation */}
        <nav className="mt-2 flex items-center gap-1 overflow-x-auto pb-0.5">
          {NAV_ITEMS.map(({ id, icon: Icon }) => {
            const active = activeModule === id;
            return (
              <button
                key={id}
                onClick={() => setActiveModule(id)}
                className={`flex items-center gap-1.5 whitespace-nowrap rounded px-2.5 py-1.5 text-[11px] font-mono font-semibold transition-colors ${
                  active
                    ? 'bg-[#E5A83B]/15 text-[#E5A83B] border border-[#E5A83B]/50'
                    : 'text-[#91A0B5] hover:text-[#E5EAF2] hover:bg-[#172231] border border-transparent'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {id}
              </button>
            );
          })}
        </nav>
      </header>

      {/* Main Content */}
      <main className="flex-1 p-3 max-w-[1800px] w-full mx-auto">{children}</main>

      {/* Footer Notice */}
      <footer className="border-t border-[#293548] bg-[#111823] px-4 py-1.5 flex flex-wrap items-center justify-between text-[11px] font-mono text-[#91A0B5]">
        <span className="flex items-center gap-1.5">
          <ShieldAlert className="h-3.5 w-3.5 text-[#E5A83B]" />
          M4DI~UciH4 GOLD TERMINAL PRO · Non-executing research terminal. Stale feeds never produce active signals.
        </span>
        <span>Bound locally to 127.0.0.1:8000 · Internal UTC → {displayTimezone}</span>
      </footer>
    </div>
  );
};
