import React, { useEffect, useRef, useState } from 'react';
import { createChart, ColorType, CrosshairMode, type UTCTimestamp } from 'lightweight-charts';
import type { CandleBar } from '../types/terminal';

interface Props {
  candles: CandleBar[];
  supports?: number[];
  resistances?: number[];
  showEma?: boolean;
  height?: number;
}

function calcEma(closes: number[], period: number): (number | null)[] {
  const k = 2 / (period + 1);
  const out: (number | null)[] = [];
  let prev: number | null = null;
  for (let i = 0; i < closes.length; i++) {
    const c = closes[i];
    if (prev === null) {
      prev = c;
    } else {
      prev = c * k + prev * (1 - k);
    }
    out.push(prev);
  }
  return out;
}

export const GoldCandlestickChart: React.FC<Props> = ({
  candles,
  supports = [],
  resistances = [],
  showEma = true,
  height = 420,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [ohlcReadout, setOhlcReadout] = useState<string>('');

  useEffect(() => {
    const el = containerRef.current;
    if (!el || candles.length === 0) return;

    const chart = createChart(el, {
      width: el.clientWidth,
      height,
      layout: {
        background: { type: ColorType.Solid, color: '#090D13' },
        textColor: '#91A0B5',
        fontFamily: 'JetBrains Mono, Consolas, monospace',
        fontSize: 11,
      },
      grid: {
        vertLines: { color: '#172231' },
        horzLines: { color: '#172231' },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: '#293548' },
      timeScale: { borderColor: '#293548', timeVisible: true },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: '#16B981',
      downColor: '#EF5350',
      borderVisible: false,
      wickUpColor: '#16B981',
      wickDownColor: '#EF5350',
    });

    // Deduplicate & enforce strictly ascending timestamps
    const seen = new Set<number>();
    const cleanBars = candles
      .map((b) => ({
        time: Math.floor(Date.parse(b.timestamp_utc) / 1000) as UTCTimestamp,
        open: b.open,
        high: b.high,
        low: b.low,
        close: b.close,
      }))
      .filter((b) => Number.isFinite(b.time))
      .sort((a, b) => a.time - b.time)
      .filter((b) => {
        if (seen.has(b.time)) return false;
        seen.add(b.time);
        return true;
      });

    candleSeries.setData(cleanBars);

    if (showEma && cleanBars.length >= 20) {
      const closes = cleanBars.map((b) => b.close);
      const ema20 = calcEma(closes, 20);
      const ema50 = calcEma(closes, 50);

      const s20 = chart.addLineSeries({ color: '#E5A83B', lineWidth: 1, title: 'EMA 20' });
      s20.setData(cleanBars.map((b, idx) => ({ time: b.time, value: ema20[idx] ?? b.close })));

      if (cleanBars.length >= 50) {
        const s50 = chart.addLineSeries({ color: '#38BDF8', lineWidth: 1, title: 'EMA 50' });
        s50.setData(cleanBars.map((b, idx) => ({ time: b.time, value: ema50[idx] ?? b.close })));
      }
    }

    supports.slice(0, 3).forEach((lvl) => {
      candleSeries.createPriceLine({
        price: lvl,
        color: '#16B981',
        lineWidth: 1,
        lineStyle: 2,
        axisLabelVisible: true,
        title: 'SUP',
      });
    });

    resistances.slice(0, 3).forEach((lvl) => {
      candleSeries.createPriceLine({
        price: lvl,
        color: '#EF5350',
        lineWidth: 1,
        lineStyle: 2,
        axisLabelVisible: true,
        title: 'RES',
      });
    });

    chart.subscribeCrosshairMove((param) => {
      if (!param.time) {
        setOhlcReadout('');
        return;
      }
      const d = param.seriesData.get(candleSeries) as { open: number; high: number; low: number; close: number } | undefined;
      if (d && d.open !== undefined) {
        setOhlcReadout(`O: ${d.open.toFixed(2)}  H: ${d.high.toFixed(2)}  L: ${d.low.toFixed(2)}  C: ${d.close.toFixed(2)}`);
      }
    });

    chart.timeScale().fitContent();

    const handleResize = () => {
      if (el) chart.applyOptions({ width: el.clientWidth });
    };
    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, [candles, supports, resistances, showEma, height]);

  return (
    <div className="relative w-full">
      {ohlcReadout && (
        <div className="absolute left-3 top-2 z-10 rounded bg-[#111823]/90 border border-[#293548] px-2 py-0.5 font-mono text-[11px] text-[#E5EAF2] tabular-nums">
          {ohlcReadout}
        </div>
      )}
      {candles.length === 0 ? (
        <div
          style={{ height }}
          className="flex items-center justify-center rounded border border-[#293548] bg-[#090D13] font-mono text-xs text-[#91A0B5]"
        >
          No verified OHLCV bars loaded for this symbol/timeframe. Sync Live or import CSV.
        </div>
      ) : (
        <div ref={containerRef} className="w-full rounded border border-[#293548] overflow-hidden" />
      )}
    </div>
  );
};
