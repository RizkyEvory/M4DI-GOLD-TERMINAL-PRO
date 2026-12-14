import React, { useEffect, useState } from 'react';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { TerminalShell } from './components/TerminalShell';
import { terminalApi } from './services/api';
import { useTerminalStore } from './store/terminalStore';
import { CommandCenterPage } from './pages/CommandCenterPage';
import { MarketPage } from './pages/MarketPage';
import { MacroPage } from './pages/MacroPage';
import { CalendarPage, NewsPage } from './pages/CalendarNewsPages';
import { QuantPage, TechnicalPage } from './pages/QuantLabPages';
import { RegimePage, SignalsPage } from './pages/RegimeSignalsPages';
import { AiAnalystPage, BacktestPage, SettingsPage } from './pages/AiBacktestSettingsPages';
import type { QuoteItem } from './types/terminal';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      staleTime: 30_000,
    },
  },
});

const TerminalWorkspace: React.FC = () => {
  const { activeModule, activeSymbol, activeTimeframe } = useTerminalStore();
  const [wsConnected, setWsConnected] = useState(false);
  const [wsQuotes, setWsQuotes] = useState<Record<string, QuoteItem> | undefined>(undefined);
  const [manualSyncing, setManualSyncing] = useState(false);

  const cmdQuery = useQuery({
    queryKey: ['command-center', activeSymbol, activeTimeframe],
    queryFn: () => terminalApi.getCommandCenter(activeSymbol, activeTimeframe, false),
  });

  useEffect(() => {
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${proto}//${window.location.host}/ws/telemetry`;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl);
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onerror = () => setWsConnected(false);
      ws.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(evt.data);
          if (parsed?.quotes) setWsQuotes(parsed.quotes);
        } catch {
          // ignore malformed frames
        }
      };
    } catch {
      setWsConnected(false);
    }
    return () => {
      if (ws) ws.close();
    };
  }, []);

  const handleRefreshAll = async () => {
    setManualSyncing(true);
    try {
      const fresh = await terminalApi.getCommandCenter(activeSymbol, activeTimeframe, true);
      queryClient.setQueryData(['command-center', activeSymbol, activeTimeframe], fresh);
    } finally {
      setManualSyncing(false);
    }
  };

  const data = cmdQuery.data;
  const mergedQuotes = wsQuotes || data?.quotes;

  return (
    <TerminalShell
      quotes={mergedQuotes}
      wsConnected={wsConnected}
      onRefreshAll={handleRefreshAll}
      isRefreshing={manualSyncing || cmdQuery.isFetching}
    >
      {activeModule === 'COMMAND CENTER' && (
        <CommandCenterPage data={data} isLoading={cmdQuery.isLoading} />
      )}
      {activeModule === 'MARKET' && (
        <MarketPage
          supports={data?.technical?.support_levels || []}
          resistances={data?.technical?.resistance_levels || []}
        />
      )}
      {activeModule === 'MACRO' && <MacroPage fundamental={data?.fundamental} />}
      {activeModule === 'CALENDAR' && <CalendarPage />}
      {activeModule === 'NEWS' && <NewsPage />}
      {activeModule === 'TECHNICAL' && <TechnicalPage technical={data?.technical} />}
      {activeModule === 'QUANT' && <QuantPage quant={data?.quant} />}
      {activeModule === 'REGIME' && <RegimePage regime={data?.regime} />}
      {activeModule === 'AI ANALYST' && <AiAnalystPage />}
      {activeModule === 'SIGNALS' && <SignalsPage signal={data?.signal} />}
      {activeModule === 'BACKTEST' && <BacktestPage />}
      {activeModule === 'SETTINGS' && <SettingsPage />}
    </TerminalShell>
  );
};

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <TerminalWorkspace />
    </QueryClientProvider>
  );
}

export default App;
