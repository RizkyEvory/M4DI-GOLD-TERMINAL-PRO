const API_BASE = '';

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${url}`, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  });
  if (!resp.ok) {
    const txt = await resp.text();
    throw new Error(`HTTP ${resp.status}: ${txt.slice(0, 200)}`);
  }
  return resp.json() as Promise<T>;
}

export const terminalApi = {
  getHealth: () => requestJson<any>('/api/health'),
  getCommandCenter: (symbol: string, timeframe: string, refresh = false) =>
    requestJson<any>(`/api/command-center?symbol=${encodeURIComponent(symbol)}&timeframe=${encodeURIComponent(timeframe)}&refresh=${refresh}`),
  getCandles: (symbol: string, timeframe: string, refresh = false) =>
    requestJson<any>(`/api/market/candles?symbol=${encodeURIComponent(symbol)}&timeframe=${encodeURIComponent(timeframe)}&limit=300&refresh=${refresh}`),
  importCandlesCsv: (body: { symbol: string; timeframe: string; csv_text: string; source_label?: string }) =>
    requestJson<any>('/api/market/import-csv', { method: 'POST', body: JSON.stringify(body) }),
  getMt5Status: () => requestJson<any>('/api/market/mt5-status'),
  getMacro: (refresh = false) => requestJson<any>(`/api/macro?refresh=${refresh}&limit=120`),
  getNews: (category = 'ALL', search = '', refresh = false) =>
    requestJson<any>(`/api/news?category=${encodeURIComponent(category)}&search=${encodeURIComponent(search)}&refresh=${refresh}`),
  getCalendar: (impact = 'ALL', currency = 'ALL') =>
    requestJson<any>(`/api/calendar?impact=${encodeURIComponent(impact)}&currency=${encodeURIComponent(currency)}`),
  createCalendarEvent: (body: Record<string, any>) =>
    requestJson<any>('/api/calendar/events', { method: 'POST', body: JSON.stringify(body) }),
  importCalendarCsv: (csv_text: string) =>
    requestJson<any>('/api/calendar/import-csv', { method: 'POST', body: JSON.stringify({ csv_text }) }),
  getSignalHistory: () => requestJson<any>('/api/signals/history?limit=30'),
  runBacktest: (body: Record<string, any>) =>
    requestJson<any>('/api/backtest/run', { method: 'POST', body: JSON.stringify(body) }),
  getBacktestHistory: () => requestJson<any>('/api/backtest/history?limit=15'),
  getAiSessions: () => requestJson<any>('/api/ai/sessions'),
  getAiTemplates: () => requestJson<any>('/api/ai/templates'),
  sendAiChat: (body: Record<string, any>) =>
    requestJson<any>('/api/ai/chat', { method: 'POST', body: JSON.stringify(body) }),
  getProviders: () => requestJson<any>('/api/system/providers'),
  testProvider: (id: string) => requestJson<any>(`/api/system/providers/${encodeURIComponent(id)}/test`, { method: 'POST' }),
  getSettings: () => requestJson<any>('/api/system/settings'),
  updateSettings: (body: Record<string, any>) =>
    requestJson<any>('/api/system/settings', { method: 'POST', body: JSON.stringify(body) }),
  createBackup: () => requestJson<any>('/api/system/backup', { method: 'POST' }),
  listBackups: () => requestJson<any>('/api/system/backups'),
  clearCache: () => requestJson<any>('/api/system/cache/clear', { method: 'POST' }),
  getLogs: () => requestJson<any>('/api/system/logs?limit=60'),
};

export function formatTimestampInTz(isoUtc: string | null | undefined, tz = 'Asia/Jakarta'): string {
  if (!isoUtc) return '—';
  const d = new Date(isoUtc);
  if (Number.isNaN(d.getTime())) return isoUtc;
  try {
    return new Intl.DateTimeFormat('en-GB', {
      timeZone: tz,
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }).format(d);
  } catch {
    return d.toISOString();
  }
}
