import { vars } from 'nativewind';
import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { useColorScheme, View } from 'react-native';

import * as storage from '@/lib/storage';

import { chartPalettes, cssVariables, palettes, rgbColor, type Scheme, type TokenName } from './tokens';

export type ThemePreference = 'dark' | 'light' | 'system';

type ThemeContextValue = {
  preference: ThemePreference;
  setPreference: (p: ThemePreference) => void;
  scheme: Scheme;
  /** Resolved colours for JS-only consumers (icons, charts, tab bar). */
  colors: Record<TokenName, string>;
  alpha: (token: TokenName, a: number) => string;
  /** Categorical colours for chart segments, in order. */
  chart: string[];
  /** Chart colour `index` (wraps around) at opacity `a`, e.g. soft picture tiles. */
  chartAlpha: (index: number, a: number) => string;
};

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const system = useColorScheme();
  const [preference, setPref] = useState<ThemePreference>('dark'); // dark by default

  useEffect(() => {
    storage.getItem('theme').then((saved) => {
      if (saved === 'dark' || saved === 'light' || saved === 'system') setPref(saved);
    });
  }, []);

  const scheme: Scheme = preference === 'system' ? (system === 'light' ? 'light' : 'dark') : preference;

  const value = useMemo<ThemeContextValue>(() => {
    const palette = palettes[scheme];
    const colors = Object.fromEntries(
      Object.entries(palette).map(([k, v]) => [k, rgbColor(v)]),
    ) as Record<TokenName, string>;
    return {
      preference,
      setPreference: (p) => {
        setPref(p);
        storage.setItem('theme', p).catch(() => undefined);
      },
      scheme,
      colors,
      alpha: (token, a) => rgbColor(palette[token], a),
      chart: chartPalettes[scheme].map((c) => rgbColor(c)),
      chartAlpha: (index, a) => {
        const list = chartPalettes[scheme];
        return rgbColor(list[((index % list.length) + list.length) % list.length], a);
      },
    };
  }, [preference, scheme]);

  const themeVars = useMemo(() => vars(cssVariables(scheme)), [scheme]);

  return (
    <ThemeContext.Provider value={value}>
      <View style={[{ flex: 1 }, themeVars]}>{children}</View>
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error('useTheme must be used inside ThemeProvider');
  return ctx;
}
