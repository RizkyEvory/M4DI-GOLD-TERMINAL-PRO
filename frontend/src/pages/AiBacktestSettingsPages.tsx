import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { PlotlyChart } from '../charts/PlotlyChart';
import { QualityBadge } from '../components/QualityBadge';
import { formatTimestampInTz, terminalApi } from '../services/api';
import { useTerminalStore } from '../store/terminalStore';
import type { ProviderHealthItem } from '../types/terminal';

export const AiAnalystPage: React.FC = () => {
  const { activeSymbol, activeTimeframe } = useTerminalStore();
  const [provider, setProvider] = useState<'deepseek' | 'openai' | 'anthropic' | 'openrouter'>('deepseek');
  const [template, setTemplate] = useState('bull_vs_bear');
  const [prompt, setPrompt] = useState('');
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [lastError, setLastError] = useState('');

  const sessQuery = useQuery({
    queryKey: ['ai-sessions'],
    queryFn: terminalApi.getAiSessions,
  });

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setLastError('');
    try {
      const res = await terminalApi.sendAiChat({
        session_id: sessionId,
        provider_id: provider,
        template,
        prompt,
        symbol: activeSymbol,
        timeframe: activeTimeframe,
      });
      setSessionId(res.session_id);
      if (!res.ok) setLastError(res.error || 'Provider offline');
      setPrompt('');
      sessQuery.refetch();
    } catch (err: any) {
      setLastError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const sessions: any[] = sessQuery.data?.sessions || [];
  const activeSession = sessions.find((s) => s.id === sessionId) || sessions[0];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 font-mono text-xs">
      <div className="rounded border border-[#293548] bg-[#111823] p-3 space-y-3">
        <div className="font-bold text-[#E5EAF2]">AI GOLD ANALYST (OPTIONAL)</div>
        <p className="text-[11px] text-[#91A0B5]">
          Receives timestamped backend telemetry only. Untrusted news is isolated; AI cannot fabricate prices or override deterministic signal scores.
        </p>

        <form onSubmit={handleSend} className="space-y-2.5">
          <div>
            <label className="block text-[10px] text-[#91A0B5] mb-1">PROVIDER</label>
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value as any)}
              className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1.5 text-[#E5EAF2]"
            >
              <option value="deepseek">DeepSeek API</option>
              <option value="openai">OpenAI API</option>
              <option value="anthropic">Anthropic Claude API</option>
              <option value="openrouter">OpenRouter (openrouter/free)</option>
            </select>
          </div>
          <div>
            <label className="block text-[10px] text-[#91A0B5] mb-1">PROMPT TEMPLATE</label>
            <select
              value={template}
              onChange={(e) => setTemplate(e.target.value)}
              className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1.5 text-[#E5EAF2]"
            >
              <option value="bull_vs_bear">Compare Bullish vs Bearish Evidence</option>
              <option value="macro_summary">Summarize Macro & Real Yields</option>
              <option value="technical_quant_explain">Explain Technical & Quant Results</option>
              <option value="scenario_analysis">Generate Scenario Analysis</option>
              <option value="news_digest">Summarize Financial News</option>
              <option value="custom">Custom Question Only</option>
            </select>
          </div>
          <div>
            <label className="block text-[10px] text-[#91A0B5] mb-1">CUSTOM QUESTION / FOCUS</label>
            <textarea
              rows={4}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder={`Ask about ${activeSymbol} ${activeTimeframe}...`}
              className="w-full rounded bg-[#090D13] border border-[#293548] p-2 text-[#E5EAF2]"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded bg-[#E5A83B] hover:bg-[#e5b85c] disabled:opacity-50 text-[#090D13] font-bold py-2"
          >
            {loading ? 'QUERYING AI...' : 'RUN AI ANALYSIS'}
          </button>
          {lastError && (
            <div className="rounded border border-[#EF5350]/40 bg-[#EF5350]/10 p-2 text-[11px] text-[#EF5350]">
              {lastError}
            </div>
          )}
        </form>
      </div>

      <div className="lg:col-span-2 rounded border border-[#293548] bg-[#111823] p-3 flex flex-col max-h-[600px]">
        <div className="font-bold text-[#E5EAF2] pb-2 border-b border-[#293548]">
          CONVERSATION TRANSCRIPT {activeSession ? `— ${activeSession.title}` : ''}
        </div>
        <div className="flex-1 overflow-y-auto space-y-2 py-3">
          {!activeSession || (activeSession.messages || []).length === 0 ? (
            <div className="text-[#91A0B5] text-xs">
              Configure DeepSeek / OpenAI / Anthropic / OpenRouter key in SETTINGS (or keep using all non-AI analytics freely).
            </div>
          ) : (
            activeSession.messages.map((m: any) => (
              <div
                key={m.id}
                className={`rounded p-2.5 border ${
                  m.role === 'user'
                    ? 'bg-[#172231] border-[#293548] text-[#E5A83B]'
                    : 'bg-[#090D13] border-[#293548] text-[#E5EAF2]'
                }`}
              >
                <div className="text-[10px] text-[#91A0B5] uppercase mb-1">
                  {m.role} {m.completion_tokens ? `· ${m.prompt_tokens}/${m.completion_tokens} tokens` : ''}
                </div>
                <div className="whitespace-pre-wrap text-xs leading-relaxed">{m.content}</div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};

export const BacktestPage: React.FC = () => {
  const { activeSymbol } = useTerminalStore();
  const [fastEma, setFastEma] = useState(20);
  const [slowEma, setSlowEma] = useState(50);
  const [atrSl, setAtrSl] = useState(1.5);
  const [tpRr, setTpRr] = useState(2.0);
  const [spread, setSpread] = useState(0.3);
  const [slippage, setSlippage] = useState(0.1);
  const [result, setResult] = useState<any>(null);
  const [running, setRunning] = useState(false);

  const histQuery = useQuery({
    queryKey: ['bt-history'],
    queryFn: terminalApi.getBacktestHistory,
  });

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    try {
      const sym = activeSymbol === 'US10Y' ? 'GC' : activeSymbol;
      const res = await terminalApi.runBacktest({
        symbol: sym,
        timeframe: 'D1',
        fast_ema: fastEma,
        slow_ema: slowEma,
        atr_sl_mult: atrSl,
        tp_rr: tpRr,
        spread,
        slippage,
        train_ratio: 0.7,
        walk_forward_folds: 3,
      });
      setResult(res);
      histQuery.refetch();
    } finally {
      setRunning(false);
    }
  };

  const eqCurve: any[] = result?.full_sample?.equity_curve || [];
  const full = result?.full_sample;

  return (
    <div className="space-y-3 font-mono text-xs">
      <div className="rounded border border-[#E6B84A]/40 bg-[#E6B84A]/10 px-3 py-2 text-[11px] text-[#E6B84A]">
        HYPOTHETICAL BACKTEST LABORATORY: Closed-bar execution at next bar open, zero look-ahead, Train/Test & Walk-Forward split. Not live returns.
      </div>

      <form onSubmit={handleRun} className="rounded border border-[#293548] bg-[#111823] p-3 grid grid-cols-2 md:grid-cols-7 gap-2 items-end">
        <div>
          <label className="text-[10px] text-[#91A0B5]">FAST EMA</label>
          <input type="number" value={fastEma} onChange={(e) => setFastEma(Number(e.target.value))} className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
        </div>
        <div>
          <label className="text-[10px] text-[#91A0B5]">SLOW EMA</label>
          <input type="number" value={slowEma} onChange={(e) => setSlowEma(Number(e.target.value))} className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
        </div>
        <div>
          <label className="text-[10px] text-[#91A0B5]">ATR SL MULT</label>
          <input type="number" step="0.1" value={atrSl} onChange={(e) => setAtrSl(Number(e.target.value))} className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
        </div>
        <div>
          <label className="text-[10px] text-[#91A0B5]">TP R:R</label>
          <input type="number" step="0.1" value={tpRr} onChange={(e) => setTpRr(Number(e.target.value))} className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
        </div>
        <div>
          <label className="text-[10px] text-[#91A0B5]">SPREAD ($)</label>
          <input type="number" step="0.05" value={spread} onChange={(e) => setSpread(Number(e.target.value))} className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
        </div>
        <div>
          <label className="text-[10px] text-[#91A0B5]">SLIPPAGE ($)</label>
          <input type="number" step="0.05" value={slippage} onChange={(e) => setSlippage(Number(e.target.value))} className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
        </div>
        <button type="submit" disabled={running} className="rounded bg-[#E5A83B] text-[#090D13] font-bold py-1.5 px-3">
          {running ? 'SIMULATING...' : 'RUN BACKTEST'}
        </button>
      </form>

      {full && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 md:grid-cols-6 gap-2">
            {[
              { k: 'TRADES', v: full.total_trades },
              { k: 'WIN RATE', v: `${full.win_rate}%` },
              { k: 'PROFIT FACTOR', v: full.profit_factor },
              { k: 'MAX DRAWDOWN', v: `${full.max_drawdown_pct}%` },
              { k: 'EXPECTANCY (R)', v: full.expectancy_r },
              { k: 'OOS EXPECTANCY', v: result.out_of_sample?.expectancy_r },
            ].map((m) => (
              <div key={m.k} className="rounded border border-[#293548] bg-[#111823] p-2.5">
                <div className="text-[10px] text-[#91A0B5]">{m.k}</div>
                <div className="mt-1 text-sm font-bold text-[#E5EAF2] tabular-nums">{m.v}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
            <div className="rounded border border-[#293548] bg-[#111823] p-3">
              <div className="font-bold text-[#E5EAF2] mb-2">HYPOTHETICAL EQUITY CURVE ($)</div>
              <PlotlyChart
                data={[
                  {
                    x: eqCurve.map((p) => p.timestamp_utc),
                    y: eqCurve.map((p) => p.equity),
                    type: 'scatter',
                    mode: 'lines',
                    line: { color: '#16B981', width: 2 },
                  },
                ]}
                height={260}
              />
            </div>

            <div className="rounded border border-[#293548] bg-[#111823] p-3">
              <div className="font-bold text-[#E5EAF2] mb-2">WALK-FORWARD VALIDATION FOLDS</div>
              <table className="w-full text-left text-[11px]">
                <thead className="text-[#91A0B5] border-b border-[#293548]">
                  <tr>
                    <th className="py-1">Fold</th>
                    <th className="py-1">Bars</th>
                    <th className="py-1">Trades</th>
                    <th className="py-1">Win Rate</th>
                    <th className="py-1">Expectancy</th>
                    <th className="py-1">PF</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#172231]">
                  {(result.walk_forward || []).map((wf: any) => (
                    <tr key={wf.fold}>
                      <td className="py-1.5">WF #{wf.fold}</td>
                      <td className="py-1.5 text-[#91A0B5]">{wf.start_bar}-{wf.end_bar}</td>
                      <td className="py-1.5">{wf.trades}</td>
                      <td className="py-1.5">{wf.win_rate}%</td>
                      <td className="py-1.5 text-[#E5A83B]">{wf.expectancy_r}R</td>
                      <td className="py-1.5">{wf.profit_factor}</td>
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

export const SettingsPage: React.FC = () => {
  const { displayTimezone, setDisplayTimezone } = useTerminalStore();
  const [avKey, setAvKey] = useState('');
  const [mdKey, setMdKey] = useState('');
  const [fredKey, setFredKey] = useState('');
  const [dsKey, setDsKey] = useState('');
  const [oaiKey, setOaiKey] = useState('');
  const [antKey, setAntKey] = useState('');
  const [orKey, setOrKey] = useState('');
  const [mt5Enabled, setMt5Enabled] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');

  const provQuery = useQuery({ queryKey: ['providers'], queryFn: terminalApi.getProviders });
  const setQuery = useQuery({ queryKey: ['settings'], queryFn: terminalApi.getSettings });
  const logsQuery = useQuery({ queryKey: ['audit-logs'], queryFn: terminalApi.getLogs });
  const bkpQuery = useQuery({ queryKey: ['backups'], queryFn: terminalApi.listBackups });

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload: Record<string, any> = { display_timezone: displayTimezone, mt5_enabled: mt5Enabled };
    if (avKey.trim()) payload.alpha_vantage_api_key = avKey.trim();
    if (mdKey.trim()) payload.metals_dev_api_key = mdKey.trim();
    if (fredKey.trim()) payload.fred_api_key = fredKey.trim();
    if (dsKey.trim()) payload.deepseek_api_key = dsKey.trim();
    if (oaiKey.trim()) payload.openai_api_key = oaiKey.trim();
    if (antKey.trim()) payload.anthropic_api_key = antKey.trim();
    if (orKey.trim()) payload.openrouter_api_key = orKey.trim();

    await terminalApi.updateSettings(payload);
    setAvKey('');
    setMdKey('');
    setFredKey('');
    setDsKey('');
    setOaiKey('');
    setAntKey('');
    setOrKey('');
    setStatusMsg('Settings saved securely on backend (.env). Credentials never leave localhost.');
    setQuery.refetch();
    provQuery.refetch();
    logsQuery.refetch();
  };

  const handleTest = async (pid: string) => {
    const res = await terminalApi.testProvider(pid);
    setStatusMsg(`Provider ${pid} test: status=${res.status}${res.error ? ` (${res.error})` : ''}`);
    provQuery.refetch();
  };

  const handleBackup = async () => {
    const res = await terminalApi.createBackup();
    setStatusMsg(`SQLite backup created: ${res.backup_file} (${res.size_bytes} bytes)`);
    bkpQuery.refetch();
    logsQuery.refetch();
  };

  const handleClearCache = async () => {
    const res = await terminalApi.clearCache();
    setStatusMsg(`Cleared ${res.cleared_entries} cached items.`);
    logsQuery.refetch();
  };

  const curSet = setQuery.data || {};
  const providers: ProviderHealthItem[] = provQuery.data?.providers || [];

  return (
    <div className="space-y-3 font-mono text-xs">
      {statusMsg && (
        <div className="rounded border border-[#16B981]/40 bg-[#16B981]/10 px-3 py-2 text-[#16B981]">{statusMsg}</div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <form onSubmit={handleSave} className="rounded border border-[#293548] bg-[#111823] p-3 space-y-2.5">
          <div className="font-bold text-[#E5EAF2]">SYSTEM CONTROL CENTER — BACKEND API & MT5 KEYS</div>
          <div className="text-[10px] text-[#91A0B5]">
            App: {curSet.app_name || 'M4DI~UciH4 GOLD TERMINAL PRO'} v{curSet.app_version || '1.0.0'} · Host {curSet.host || '127.0.0.1'}:{curSet.port || 8000}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            <div>
              <label className="text-[10px] text-[#91A0B5]">ALPHA VANTAGE KEY ({curSet.alpha_vantage_api_key_masked || 'unset'})</label>
              <input type="password" value={avKey} onChange={(e) => setAvKey(e.target.value)} placeholder="Enter new key" className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
            </div>
            <div>
              <label className="text-[10px] text-[#91A0B5]">METALS.DEV KEY ({curSet.metals_dev_api_key_masked || 'unset'})</label>
              <input type="password" value={mdKey} onChange={(e) => setMdKey(e.target.value)} placeholder="Enter Metals.Dev key" className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
            </div>
            <div>
              <label className="text-[10px] text-[#91A0B5]">FRED API KEY ({curSet.fred_api_key_masked || 'public CSV'})</label>
              <input type="password" value={fredKey} onChange={(e) => setFredKey(e.target.value)} placeholder="Enter new key" className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
            </div>
            <div>
              <label className="text-[10px] text-[#91A0B5]">DEEPSEEK KEY ({curSet.deepseek_api_key_masked || 'unset'})</label>
              <input type="password" value={dsKey} onChange={(e) => setDsKey(e.target.value)} placeholder="Enter new key" className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
            </div>
            <div>
              <label className="text-[10px] text-[#91A0B5]">OPENAI KEY ({curSet.openai_api_key_masked || 'unset'})</label>
              <input type="password" value={oaiKey} onChange={(e) => setOaiKey(e.target.value)} placeholder="Enter new key" className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
            </div>
            <div>
              <label className="text-[10px] text-[#91A0B5]">ANTHROPIC KEY ({curSet.anthropic_api_key_masked || 'unset'})</label>
              <input type="password" value={antKey} onChange={(e) => setAntKey(e.target.value)} placeholder="Enter new key" className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
            </div>
            <div>
              <label className="text-[10px] text-[#91A0B5]">OPENROUTER KEY ({curSet.openrouter_api_key_masked || 'unset'})</label>
              <input type="password" value={orKey} onChange={(e) => setOrKey(e.target.value)} placeholder="Enter OpenRouter key (openrouter/free)" className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]" />
            </div>
            <div>
              <label className="text-[10px] text-[#91A0B5]">DISPLAY TIMEZONE</label>
              <select value={displayTimezone} onChange={(e) => setDisplayTimezone(e.target.value)} className="w-full rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]">
                <option value="Asia/Jakarta">Asia/Jakarta</option>
                <option value="UTC">UTC</option>
                <option value="America/New_York">America/New_York</option>
                <option value="Europe/London">Europe/London</option>
              </select>
            </div>
          </div>

          <label className="flex items-center gap-2 text-[11px] text-[#E5EAF2] pt-1">
            <input type="checkbox" checked={mt5Enabled} onChange={(e) => setMt5Enabled(e.target.checked)} />
            Enable Read-Only Local MetaTrader 5 Bridge (Optional)
          </label>

          <div className="flex flex-wrap gap-2 pt-1">
            <button type="submit" className="rounded bg-[#E5A83B] text-[#090D13] font-bold px-3 py-1.5">
              Save Backend Config
            </button>
            <button type="button" onClick={handleBackup} className="rounded bg-[#172231] border border-[#293548] hover:border-[#E5A83B] px-3 py-1.5 text-[#E5EAF2]">
              Backup SQLite DB
            </button>
            <button type="button" onClick={handleClearCache} className="rounded bg-[#172231] border border-[#293548] hover:border-[#E5A83B] px-3 py-1.5 text-[#E5EAF2]">
              Clear Request Cache
            </button>
          </div>
        </form>

        {/* Provider Health Table */}
        <div className="rounded border border-[#293548] bg-[#111823] p-3 overflow-x-auto">
          <div className="font-bold text-[#E5EAF2] mb-2">PROVIDER HEALTH & CONNECTION TESTER</div>
          <table className="w-full text-left text-[11px]">
            <thead className="text-[#91A0B5] border-b border-[#293548]">
              <tr>
                <th className="py-1 pr-2">Provider</th>
                <th className="py-1 pr-2">Cat</th>
                <th className="py-1 pr-2">Status</th>
                <th className="py-1 pr-2">Latency</th>
                <th className="py-1">Test</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#172231]">
              {providers.map((p) => (
                <tr key={p.provider_id}>
                  <td className="py-1.5 pr-2 font-bold text-[#E5EAF2]">{p.name}</td>
                  <td className="py-1.5 pr-2 text-[#91A0B5]">{p.category}</td>
                  <td className="py-1.5 pr-2">
                    <QualityBadge status={p.status} compact />
                  </td>
                  <td className="py-1.5 pr-2 text-[#91A0B5]">{p.latency_ms ? `${p.latency_ms}ms` : '—'}</td>
                  <td className="py-1.5">
                    <button
                      onClick={() => handleTest(p.provider_id)}
                      className="rounded bg-[#172231] border border-[#293548] hover:border-[#E5A83B] px-2 py-0.5 text-[10px]"
                    >
                      Ping
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="rounded border border-[#293548] bg-[#111823] p-3">
          <div className="font-bold text-[#E5EAF2] mb-1">DATABASE BACKUPS</div>
          {(bkpQuery.data?.backups || []).map((b: any) => (
            <div key={b.filename} className="flex justify-between border-b border-[#172231] py-1 text-[11px]">
              <span>{b.filename}</span>
              <span className="text-[#91A0B5]">{b.size_bytes} bytes</span>
            </div>
          ))}
        </div>
        <div className="rounded border border-[#293548] bg-[#111823] p-3 max-h-52 overflow-y-auto">
          <div className="font-bold text-[#E5EAF2] mb-1">RECENT SYSTEM AUDIT LOGS</div>
          {(logsQuery.data?.logs || []).map((l: any) => (
            <div key={l.id} className="border-b border-[#172231] py-1 text-[11px]">
              <span className="text-[#E5A83B]">[{l.component}:{l.action}]</span>{' '}
              <span className="text-[#91A0B5]">{formatTimestampInTz(l.created_at_utc, displayTimezone)}</span> — {l.message}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
