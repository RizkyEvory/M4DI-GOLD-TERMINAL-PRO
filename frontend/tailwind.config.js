/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: '#090D13',
          panel: '#111823',
          panel2: '#172231',
          border: '#293548',
          text: '#E5EAF2',
          muted: '#91A0B5',
          bull: '#16B981',
          bear: '#EF5350',
          neutral: '#E6B84A',
          accent: '#E5A83B',
        },
      },
      fontFamily: {
        mono: ['"JetBrains Mono"', '"Cascadia Mono"', 'Consolas', 'monospace'],
        sans: ['"Inter"', 'system-ui', '-apple-system', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
