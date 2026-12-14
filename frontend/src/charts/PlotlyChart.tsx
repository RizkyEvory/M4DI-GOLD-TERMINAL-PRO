import React, { useEffect, useRef } from 'react';
import Plotly from 'plotly.js-cartesian-dist-min';

interface Props {
  data: any[];
  layout?: Record<string, any>;
  height?: number;
}

export const PlotlyChart: React.FC<Props> = ({ data, layout = {}, height = 280 }) => {
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    const mergedLayout = {
      height,
      margin: { t: 28, r: 16, b: 36, l: 48 },
      paper_bgcolor: '#111823',
      plot_bgcolor: '#090D13',
      font: { color: '#91A0B5', family: 'JetBrains Mono, monospace', size: 10 },
      xaxis: { gridcolor: '#172231', linecolor: '#293548' },
      yaxis: { gridcolor: '#172231', linecolor: '#293548' },
      ...layout,
    };

    Plotly.newPlot(el, data, mergedLayout, { responsive: true, displayModeBar: false });
    return () => {
      Plotly.purge(el);
    };
  }, [data, layout, height]);

  return <div ref={ref} className="w-full rounded border border-[#293548] overflow-hidden" />;
};
