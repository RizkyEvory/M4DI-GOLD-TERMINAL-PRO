/// <reference types="vite/client" />

declare module 'plotly.js-cartesian-dist-min' {
  const Plotly: {
    newPlot: (el: HTMLElement, data: any[], layout?: Record<string, any>, config?: Record<string, any>) => void;
    purge: (el: HTMLElement) => void;
  };
  export default Plotly;
}
