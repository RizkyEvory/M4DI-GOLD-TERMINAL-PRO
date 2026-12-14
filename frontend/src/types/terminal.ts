export type ModuleId =
  | 'COMMAND CENTER'
  | 'MARKET'
  | 'MACRO'
  | 'CALENDAR'
  | 'NEWS'
  | 'TECHNICAL'
  | 'QUANT'
  | 'REGIME'
  | 'AI ANALYST'
  | 'SIGNALS'
  | 'BACKTEST'
  | 'SETTINGS';

export type QualityStatus = 'LIVE' | 'DELAYED' | 'STALE' | 'OFFLINE' | 'UNVERIFIED';

export interface QuoteItem {
  symbol: string;
  display_name?: string;
  label?: string;
  instrument_type: string;
  provider_id: string;
  price: number | null;
  bid?: number | null;
  ask?: number | null;
  daily_change?: number | null;
  daily_change_pct?: number | null;
  price_type?: string;
  currency?: string;
  data_quality_status: QualityStatus;
  timestamp_utc?: string | null;
  error?: string;
  limitations?: string[];
}

export interface CandleBar {
  timestamp_utc: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number | null;
  is_closed?: boolean;
}

export interface CommandCenterResponse {
  symbol: string;
  timeframe: string;
  display_timezone: string;
  quotes: Record<string, QuoteItem>;
  candles_meta: {
    provider_id: string;
    instrument_type: string;
    data_quality_status: QualityStatus;
    count: number;
    limitations: string[];
  };
  fundamental: Record<string, any>;
  technical: Record<string, any>;
  quant: Record<string, any>;
  regime: Record<string, any>;
  signal: Record<string, any>;
  latest_news: NewsArticleItem[];
  upcoming_events: EconomicEventItem[];
}

export interface NewsArticleItem {
  id: number;
  title: string;
  publisher: string;
  url: string;
  category: string;
  related_instruments: string;
  summary: string;
  sentiment_label: string;
  sentiment_source: string;
  published_utc: string;
}

export interface EconomicEventItem {
  id: number;
  event_name: string;
  currency: string;
  country: string;
  scheduled_utc: string;
  impact_level: 'HIGH' | 'MEDIUM' | 'LOW';
  actual: string | null;
  forecast: string | null;
  previous: string | null;
  revision?: string | null;
  source: string;
}

export interface ProviderHealthItem {
  provider_id: string;
  name: string;
  category: string;
  is_enabled: boolean;
  requires_api_key: boolean;
  key_configured: boolean;
  rate_limit_per_min: number;
  documentation_url: string;
  notes: string;
  status: QualityStatus;
  latency_ms: number | null;
  requests_today: number;
  last_error: string;
  checked_at_utc: string | null;
}
