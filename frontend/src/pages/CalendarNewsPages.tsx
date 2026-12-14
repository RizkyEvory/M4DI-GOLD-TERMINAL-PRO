import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { formatTimestampInTz, terminalApi } from '../services/api';
import { useTerminalStore } from '../store/terminalStore';
import type { EconomicEventItem, NewsArticleItem } from '../types/terminal';

const NEWS_CATEGORIES = [
  'ALL',
  'Gold',
  'USD',
  'Federal Reserve',
  'Inflation',
  'Employment',
  'Geopolitics',
  'Treasury',
  'Global financial markets',
];

export const CalendarPage: React.FC = () => {
  const { displayTimezone, setDisplayTimezone } = useTerminalStore();
  const [impact, setImpact] = useState('ALL');
  const [currency, setCurrency] = useState('ALL');
  const [showAdd, setShowAdd] = useState(false);
  const [evName, setEvName] = useState('');
  const [evUtc, setEvUtc] = useState('2026-12-20T13:30:00Z');
  const [evImpact, setEvImpact] = useState<'HIGH' | 'MEDIUM' | 'LOW'>('HIGH');
  const [evPrev, setEvPrev] = useState('');
  const [evFcst, setEvFcst] = useState('');

  const calQuery = useQuery({
    queryKey: ['calendar', impact, currency],
    queryFn: () => terminalApi.getCalendar(impact, currency),
  });

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!evName.trim()) return;
    await terminalApi.createCalendarEvent({
      event_name: evName,
      currency: 'USD',
      country: 'United States',
      scheduled_utc: evUtc,
      impact_level: evImpact,
      previous: evPrev || null,
      forecast: evFcst || null,
      source: 'manual_entry',
    });
    setEvName('');
    setShowAdd(false);
    calQuery.refetch();
  };

  const getCountdown = (isoUtc: string) => {
    const diff = Date.parse(isoUtc) - Date.now();
    if (Number.isNaN(diff)) return '—';
    if (diff < 0) return 'RELEASED';
    const hrs = Math.floor(diff / 3_600_000);
    const days = Math.floor(hrs / 24);
    return days > 0 ? `${days}d ${hrs % 24}h` : `${hrs}h ${Math.floor((diff % 3_600_000) / 60_000)}m`;
  };

  const events: EconomicEventItem[] = calQuery.data?.events || [];

  return (
    <div className="space-y-3">
      <div className="rounded border border-[#293548] bg-[#111823] p-3 flex flex-wrap items-center justify-between gap-2 font-mono text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-bold text-[#E5EAF2]">ECONOMIC CALENDAR</span>
          <select
            value={impact}
            onChange={(e) => setImpact(e.target.value)}
            className="rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]"
          >
            <option value="ALL">All Impact</option>
            <option value="HIGH">HIGH Only</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
          <select
            value={currency}
            onChange={(e) => setCurrency(e.target.value)}
            className="rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]"
          >
            <option value="ALL">All CCY</option>
            <option value="USD">USD</option>
            <option value="EUR">EUR</option>
          </select>
          <select
            value={displayTimezone}
            onChange={(e) => setDisplayTimezone(e.target.value)}
            className="rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5A83B]"
          >
            <option value="Asia/Jakarta">Asia/Jakarta (WIB)</option>
            <option value="UTC">UTC</option>
            <option value="America/New_York">America/New_York</option>
            <option value="Europe/London">Europe/London</option>
          </select>
        </div>
        <button
          onClick={() => setShowAdd((v) => !v)}
          className="px-3 py-1 rounded bg-[#E5A83B] text-[#090D13] font-bold text-[11px]"
        >
          + Add Verified Event
        </button>
      </div>

      {showAdd && (
        <form onSubmit={handleAdd} className="rounded border border-[#293548] bg-[#111823] p-3 grid grid-cols-1 md:grid-cols-7 gap-2 font-mono text-xs">
          <input
            placeholder="Event Name (e.g. US CPI YoY)"
            value={evName}
            onChange={(e) => setEvName(e.target.value)}
            className="md:col-span-2 rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]"
            required
          />
          <input
            placeholder="UTC ISO Timestamp"
            value={evUtc}
            onChange={(e) => setEvUtc(e.target.value)}
            className="rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]"
            required
          />
          <select
            value={evImpact}
            onChange={(e) => setEvImpact(e.target.value as any)}
            className="rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]"
          >
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
          <input
            placeholder="Forecast (Optional)"
            value={evFcst}
            onChange={(e) => setEvFcst(e.target.value)}
            className="rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]"
          />
          <input
            placeholder="Previous (Optional)"
            value={evPrev}
            onChange={(e) => setEvPrev(e.target.value)}
            className="rounded bg-[#090D13] border border-[#293548] px-2 py-1 text-[#E5EAF2]"
          />
          <button type="submit" className="rounded bg-[#16B981] text-[#090D13] font-bold px-3 py-1">
            Save Event
          </button>
        </form>
      )}

      <div className="rounded border border-[#293548] bg-[#111823] p-3 overflow-x-auto">
        <table className="w-full text-left font-mono text-xs">
          <thead className="text-[#91A0B5] border-b border-[#293548]">
            <tr>
              <th className="py-2 pr-3">Scheduled ({displayTimezone})</th>
              <th className="py-2 pr-3">Countdown</th>
              <th className="py-2 pr-3">CCY</th>
              <th className="py-2 pr-3">Event</th>
              <th className="py-2 pr-3">Impact</th>
              <th className="py-2 pr-3">Actual</th>
              <th className="py-2 pr-3">Forecast</th>
              <th className="py-2 pr-3">Previous</th>
              <th className="py-2">Source</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#172231]">
            {events.map((ev) => (
              <tr key={ev.id}>
                <td className="py-2 pr-3 text-[#91A0B5] whitespace-nowrap">
                  {formatTimestampInTz(ev.scheduled_utc, displayTimezone)}
                </td>
                <td className="py-2 pr-3 text-[#E5A83B]">{getCountdown(ev.scheduled_utc)}</td>
                <td className="py-2 pr-3 font-bold text-[#E5EAF2]">{ev.currency}</td>
                <td className="py-2 pr-3 text-[#E5EAF2]">{ev.event_name}</td>
                <td className="py-2 pr-3">
                  <span
                    className={`px-1.5 py-0.5 rounded text-[10px] ${
                      ev.impact_level === 'HIGH'
                        ? 'bg-[#EF5350]/20 text-[#EF5350]'
                        : ev.impact_level === 'MEDIUM'
                          ? 'bg-[#E6B84A]/20 text-[#E6B84A]'
                          : 'bg-[#91A0B5]/20 text-[#91A0B5]'
                    }`}
                  >
                    {ev.impact_level}
                  </span>
                </td>
                <td className="py-2 pr-3 text-[#16B981]">{ev.actual ?? '—'}</td>
                <td className="py-2 pr-3 text-[#91A0B5]">{ev.forecast ?? '—'}</td>
                <td className="py-2 pr-3 text-[#91A0B5]">{ev.previous ?? '—'}</td>
                <td className="py-2 text-[#91A0B5] text-[11px]">{ev.source}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const NewsPage: React.FC = () => {
  const { displayTimezone } = useTerminalStore();
  const [category, setCategory] = useState('ALL');
  const [search, setSearch] = useState('');

  const newsQuery = useQuery({
    queryKey: ['news', category, search],
    queryFn: () => terminalApi.getNews(category, search, true),
  });

  const articles: NewsArticleItem[] = newsQuery.data?.articles || [];

  return (
    <div className="space-y-3">
      <div className="rounded border border-[#293548] bg-[#111823] p-3 flex flex-wrap items-center justify-between gap-2 font-mono text-xs">
        <div className="flex flex-wrap items-center gap-1.5">
          {NEWS_CATEGORIES.map((c) => (
            <button
              key={c}
              onClick={() => setCategory(c)}
              className={`px-2 py-1 rounded border text-[11px] ${
                category === c
                  ? 'bg-[#E5A83B]/15 text-[#E5A83B] border-[#E5A83B]'
                  : 'bg-[#090D13] text-[#91A0B5] border-[#293548]'
              }`}
            >
              {c}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <input
            placeholder="Search headlines..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="rounded bg-[#090D13] border border-[#293548] px-2.5 py-1 text-[#E5EAF2]"
          />
          <button
            onClick={() => newsQuery.refetch()}
            className="px-3 py-1 rounded bg-[#E5A83B] text-[#090D13] font-bold"
          >
            Fetch RSS
          </button>
        </div>
      </div>

      <div className="rounded border border-[#E6B84A]/30 bg-[#E6B84A]/10 px-3 py-1.5 font-mono text-[11px] text-[#E6B84A]">
        {newsQuery.data?.disclaimer || 'Official RSS aggregation only. Headline wording is NEVER treated as confirmed market impact.'}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {articles.map((art) => (
          <div key={art.id} className="rounded border border-[#293548] bg-[#111823] p-3 space-y-1.5">
            <div className="flex items-center justify-between font-mono text-[10px] text-[#91A0B5]">
              <span className="text-[#E5A83B] font-bold">
                {art.publisher} · {art.category}
              </span>
              <span>{formatTimestampInTz(art.published_utc, displayTimezone)}</span>
            </div>
            <a
              href={art.url}
              target="_blank"
              rel="noreferrer"
              className="block text-sm font-semibold text-[#E5EAF2] hover:text-[#E5A83B]"
            >
              {art.title}
            </a>
            {art.summary && <p className="text-xs text-[#91A0B5] line-clamp-2">{art.summary}</p>}
            <div className="flex items-center justify-between pt-1 font-mono text-[10px]">
              <span className="text-[#91A0B5]">Instruments: {art.related_instruments}</span>
              <span className="px-1.5 py-0.5 rounded bg-[#172231] border border-[#293548] text-[#E6B84A]">
                {art.sentiment_label} ({art.sentiment_source})
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
