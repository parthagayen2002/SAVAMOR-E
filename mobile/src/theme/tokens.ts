/**
 * "Midnight Mint" design tokens: midnight-navy surfaces with a mint accent. Dark is the default.
 *
 * Colours are "R G B" triples. Tailwind classes (bg-surface, text-ink, …) read them as CSS
 * variables (see tailwind.config.js); JS-only consumers (tab bar, icons, charts, status bar) use
 * `rgbColor()`. Contrast rules are enforced by src/__tests__/tokens.test.ts:
 *   ink on bg/surface/raised ≥ 7:1 · muted ≥ 4.5:1 · accent/danger/warn/ok text ≥ 4.5:1 on surface
 *   · on-accent on accent ≥ 4.5:1 · faint (placeholders, axis labels) ≥ 3:1.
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
  | 'accent-soft'
  | 'on-accent'
  | 'danger'
  | 'warn'
  | 'ok'
  | 'info';

export const palettes: Record<Scheme, Record<TokenName, string>> = {
  dark: {
    bg: '9 14 28', //          #090E1C midnight
    surface: '16 24 43', //    #10182B
    raised: '25 36 61', //     #19243D
    line: '38 52 82', //       #263452
    ink: '235 242 250', //     #EBF2FA
    muted: '155 170 194', //   #9BAAC2
    faint: '108 123 150', //   #6C7B96
    accent: '78 227 180', //   #4EE3B4 mint
    'accent-soft': '22 64 62', // #16403E mint wash for hero/selected states
    'on-accent': '3 34 25', // #032219
    danger: '255 123 135', //  #FF7B87
    warn: '255 200 99', //     #FFC863
    ok: '78 227 180', //       same as accent
    info: '125 181 255', //    #7DB5FF forecast band / neutral highlights
  },
  light: {
    bg: '243 247 251', //      #F3F7FB
    surface: '255 255 255',
    raised: '233 240 247', //  #E9F0F7
    line: '214 223 235', //    #D6DFEB
    ink: '12 20 38', //        #0C1426
    muted: '79 92 117', //     #4F5C75
    faint: '128 140 162', //   #808CA2
    accent: '5 122 90', //     #057A5A deep mint (readable on white)
    'accent-soft': '219 245 236', // #DBF5EC
    'on-accent': '255 255 255',
    danger: '196 33 52', //    #C42134
    warn: '146 92 0', //       #925C00
    ok: '5 122 90',
    info: '37 92 196', //      #255CC4
  },
};

/**
 * Categorical colours for chart segments (budget bar, legends). Ordered so neighbours differ in
 * hue and lightness; each is ≥ 3:1 against its scheme's surface (graphical-object contrast).
 */
export const chartPalettes: Record<Scheme, string[]> = {
  dark: ['78 227 180', '125 181 255', '255 200 99', '240 140 200', '170 150 255', '255 150 100'],
  light: ['5 122 90', '37 92 196', '166 105 0', '186 50 130', '104 80 210', '200 80 30'],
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

/** WCAG 2.x contrast ratio between two "R G B" triples. */
export function contrastRatio(a: string, b: string): number {
  const luminance = (triple: string) => {
    const [r, g, b] = triple.split(' ').map((v) => {
      const c = Number(v) / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
