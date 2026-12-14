import { create } from 'zustand';
import type { ModuleId } from '../types/terminal';

interface TerminalState {
  activeModule: ModuleId;
  activeSymbol: 'XAUUSD' | 'GC' | 'GLD' | 'DXY' | 'US10Y';
  activeTimeframe: 'M1' | 'M5' | 'M15' | 'M30' | 'H1' | 'H4' | 'D1' | 'W1';
  displayTimezone: string;
  hiddenWidgets: string[];
  setActiveModule: (m: ModuleId) => void;
  setActiveSymbol: (s: 'XAUUSD' | 'GC' | 'GLD' | 'DXY' | 'US10Y') => void;
  setActiveTimeframe: (tf: 'M1' | 'M5' | 'M15' | 'M30' | 'H1' | 'H4' | 'D1' | 'W1') => void;
  setDisplayTimezone: (tz: string) => void;
  toggleWidget: (id: string) => void;
}

export const useTerminalStore = create<TerminalState>((set) => ({
  activeModule: 'COMMAND CENTER',
  activeSymbol: 'GC',
  activeTimeframe: 'D1',
  displayTimezone: 'Asia/Jakarta',
  hiddenWidgets: [],
  setActiveModule: (activeModule) => set({ activeModule }),
  setActiveSymbol: (activeSymbol) => set({ activeSymbol }),
  setActiveTimeframe: (activeTimeframe) => set({ activeTimeframe }),
  setDisplayTimezone: (displayTimezone) => set({ displayTimezone }),
  toggleWidget: (id) =>
    set((st) => ({
      hiddenWidgets: st.hiddenWidgets.includes(id)
        ? st.hiddenWidgets.filter((w) => w !== id)
        : [...st.hiddenWidgets, id],
    })),
}));
