/**
 * Colour tokens as "R G B" triples. Tailwind classes (bg-surface, text-ink, …) read them as CSS
 * variables; JS-only consumers (tab bar, icons, charts, status bar) use `rgbColor()`.
 * Dark is the default theme.
 */
export type Scheme = 'dark' | 'light';
export type TokenName =
  | 'bg'
  | 'surface'
  | 'raised'
  | 'line'
  | 'ink'
  | 'muted'
  | 'faint'
  | 'accent'
  | 'on-accent'
  | 'danger'
  | 'warn'
  | 'ok';

export const palettes: Record<Scheme, Record<TokenName, string>> = {
  dark: {
    bg: '11 15 20',
    surface: '19 25 34',
    raised: '28 36 49',
    line: '40 50 66',
    ink: '236 240 245',
    muted: '150 162 178',
    faint: '96 108 126',
    accent: '61 220 151',
    'on-accent': '5 28 18',
    danger: '248 113 113',
    warn: '251 191 36',
    ok: '52 211 153',
  },
  light: {
    bg: '245 247 250',
    surface: '255 255 255',
    raised: '238 241 245',
    line: '222 227 234',
    ink: '17 24 39',
    muted: '88 99 115',
    faint: '146 155 168',
    accent: '4 140 98',
    'on-accent': '255 255 255',
    danger: '215 38 38',
    warn: '170 110 0',
    ok: '4 140 98',
  },
};

export function rgbColor(triple: string, alpha = 1): string {
  const [r, g, b] = triple.split(' ');
  return alpha === 1 ? `rgb(${r}, ${g}, ${b})` : `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

export function cssVariables(scheme: Scheme): Record<`--${string}`, string> {
  const out: Record<`--${string}`, string> = {};
  for (const [name, value] of Object.entries(palettes[scheme])) out[`--${name}`] = value;
  return out;
}
