/**
 * Cartoon design tokens: "Mint Pop" (light, the default) and "Night Toon" (dark).
 * Thick dark outlines, hard "sticker" shadows, bright fills with dark text on them.
 *
 * Colours are "R G B" triples. Tailwind classes (bg-surface, text-ink, border-outline, …) read
 * them as CSS variables (see tailwind.config.js); JS-only consumers (tab bar, icons, charts,
 * shadows) use `rgbColor()`. Contrast rules are enforced by src/__tests__/tokens.test.ts.
 *
 * Two kinds of mint:
 *   accent → mint you can READ (text, icons): deep mint on cream, bright mint on navy.
 *   mint   → mint you FILL with (buttons, hero, + button); always paired with `on-accent` text.
 */
export type Scheme = 'dark' | 'light';
export type TokenName =
  | 'bg'
  | 'surface'
  | 'raised'
  | 'line'
  | 'outline'
  | 'ink'
  | 'muted'
  | 'faint'
  | 'accent'
  | 'mint'
  | 'accent-soft'
  | 'on-accent'
  | 'pop'
  | 'sun'
  | 'danger'
  | 'danger-fill'
  | 'warn'
  | 'ok'
  | 'info';

export const palettes: Record<Scheme, Record<TokenName, string>> = {
  light: {
    // Mint Pop
    bg: '255 248 236', //       #FFF8EC cream paper
    surface: '255 255 255',
    raised: '243 235 221', //   #F3EBDD
    line: '230 220 203', //     #E6DCCB soft dividers inside cards
    outline: '30 27 46', //     #1E1B2E cartoon outlines + shadows
    ink: '30 27 46', //         #1E1B2E
    muted: '91 86 112', //      #5B5670 muted ink
    faint: '128 122 146', //    #807A92
    accent: '4 122 90', //      #047A5A readable mint
    mint: '79 227 180', //      #4FE3B4 bright mint fill
    'accent-soft': '214 248 236', // #D6F8EC selected states
    'on-accent': '30 27 46', // dark text on bright fills
    pop: '255 143 163', //      #FF8FA3 pink buttons
    sun: '255 216 77', //       #FFD84D yellow badges / decoration
    danger: '190 30 50', //     #BE1E32
    'danger-fill': '255 225 229', // #FFE1E5
    warn: '138 90 0', //        #8A5A00 readable amber text
    ok: '4 122 90',
    info: '37 92 196', //       #255CC4
  },
  dark: {
    // Night Toon
    bg: '23 21 59', //          #17153B
    surface: '37 34 98', //     #252262
    raised: '50 46 122', //     #322E7A
    line: '62 57 140', //       #3E398C
    outline: '8 7 28', //       #08071C
    ink: '255 247 230', //      #FFF7E6
    muted: '204 198 240', //    #CCC6F0
    faint: '156 149 205', //    #9C95CD
    accent: '79 227 180', //    #4FE3B4 bright mint reads fine on navy
    mint: '79 227 180',
    'accent-soft': '33 74 96', // #214A60
    'on-accent': '16 24 48', // #101830 dark text on bright fills
    pop: '255 143 163',
    sun: '255 216 77',
    danger: '255 150 162', //   #FF96A2
    'danger-fill': '66 32 84', // #422054
    warn: '255 216 77',
    ok: '79 227 180',
    info: '140 190 255', //     #8CBEFF
  },
};

/**
 * Bright categorical fills for chart segments and picture tiles. Every mark is drawn with an
 * `outline` border, so contrast comes from the outline (tested ≥ 3:1), not the fill.
 * Order: 0 mint · 1 blue · 2 yellow · 3 pink · 4 violet · 5 orange.
 */
export const chartPalettes: Record<Scheme, string[]> = {
  light: ['79 227 180', '125 181 255', '255 216 77', '255 143 163', '183 156 255', '255 159 67'],
  dark: ['79 227 180', '125 181 255', '255 216 77', '255 143 163', '183 156 255', '255 159 67'],
};

/**
 * Spending heatmap: one hue (mint), level 0 = nothing spent (neutral), 1→4 = more. Darker means
 * more on cream; brighter means more on navy. Checked with the dataviz ordinal validator
 * (monotone lightness, ΔL ≥ 0.06 per step, light end ≥ 2:1 against the card).
 * `heatText` is the readable label colour on each level (≥ 4.3:1).
 */
export const heatRamps: Record<Scheme, string[]> = {
  light: ['243 235 221', '63 196 149', '31 164 119', '14 138 98', '3 94 69'],
  dark: ['50 46 122', '39 122 117', '47 156 136', '62 194 160', '92 240 194'],
};
export const heatText: Record<Scheme, string[]> = {
  light: ['30 27 46', '30 27 46', '30 27 46', '255 255 255', '255 255 255'],
  dark: ['255 247 230', '255 247 230', '16 24 48', '16 24 48', '16 24 48'],
};

/** Shape tokens shared by both themes. */
export const shape = {
  border: 2.5, // outline width
  radius: 22, // cards
  shadow: 4, // hard shadow offset for cards
  shadowSmall: 2, // buttons, tiles, chips
} as const;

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
