import { vars } from 'nativewind';
import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { useColorScheme, View, type ViewStyle } from 'react-native';

import * as storage from '@/lib/storage';

import { chartPalettes, cssVariables, heatRamps, heatText, palettes, rgbColor, shape, type Scheme, type TokenName } from './tokens';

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
  /** Heatmap levels 0 (nothing) → 4 (most), and the readable text colour on each. */
  heat: string[];
  heatText: string[];
  /** Hard, unblurred "sticker" shadows (boxShadow works on Android, iOS and web). */
  shadow: { card: ViewStyle; small: ViewStyle; pressed: ViewStyle };
  /**
   * The theme's CSS variables as a style. Apply it to the root of anything rendered outside the
   * app's tree (a Modal is a portal on web), or `bg-*` / `text-*` classes lose their colours.
   */
  themeVars: ViewStyle;
};

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const system = useColorScheme();
  const [preference, setPref] = useState<ThemePreference>('light'); // Mint Pop (light) by default; Night Toon in Settings

  useEffect(() => {
    storage.getItem('theme').then((saved) => {
      if (saved === 'dark' || saved === 'light' || saved === 'system') setPref(saved);
    });
  }, []);

  const scheme: Scheme = preference === 'system' ? (system === 'light' ? 'light' : 'dark') : preference;

  const themeVars = useMemo(() => vars(cssVariables(scheme)) as ViewStyle, [scheme]);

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
      heat: heatRamps[scheme].map((c) => rgbColor(c)),
      heatText: heatText[scheme].map((c) => rgbColor(c)),
      shadow: {
        card: { boxShadow: `${shape.shadow}px ${shape.shadow}px 0px ${colors.outline}` },
        small: { boxShadow: `${shape.shadowSmall}px ${shape.shadowSmall + 1}px 0px ${colors.outline}` },
        // The press animation (useTap sink) moves the element down; the shadow just collapses.
        pressed: { boxShadow: `0px 0px 0px ${colors.outline}` },
      },
      themeVars,
    };
  }, [preference, scheme, themeVars]);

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
