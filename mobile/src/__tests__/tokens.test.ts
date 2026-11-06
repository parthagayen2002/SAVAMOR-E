import { chartPalettes, contrastRatio, cssVariables, palettes, type Scheme } from '@/theme/tokens';

const schemes: Scheme[] = ['light', 'dark'];

describe.each(schemes)('cartoon %s palette', (scheme) => {
  const p = palettes[scheme];

  it.each(['bg', 'surface', 'raised'] as const)('ink on %s is at least 7:1', (bg) => {
    expect(contrastRatio(p.ink, p[bg])).toBeGreaterThanOrEqual(7);
  });

  it.each(['bg', 'surface', 'raised'] as const)('muted text on %s is at least 4.5:1', (bg) => {
    expect(contrastRatio(p.muted, p[bg])).toBeGreaterThanOrEqual(4.5);
  });

  it.each(['accent', 'danger', 'warn', 'ok', 'info'] as const)('%s text on surface and bg is at least 4.5:1', (fg) => {
    expect(contrastRatio(p[fg], p.surface)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(p[fg], p.bg)).toBeGreaterThanOrEqual(4.5);
  });

  it.each(['mint', 'pop', 'sun'] as const)('dark text on the bright %s fill is at least 7:1', (fill) => {
    expect(contrastRatio(p['on-accent'], p[fill])).toBeGreaterThanOrEqual(7);
  });

  it('selected states and the danger card stay readable', () => {
    expect(contrastRatio(p.ink, p['accent-soft'])).toBeGreaterThanOrEqual(7);
    expect(contrastRatio(p.accent, p['accent-soft'])).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(p.danger, p['danger-fill'])).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(p.ink, p['danger-fill'])).toBeGreaterThanOrEqual(7);
  });

  it('faint (placeholders, axis labels) is at least 3:1 on surface', () => {
    expect(contrastRatio(p.faint, p.surface)).toBeGreaterThanOrEqual(3);
  });

  it('every bright chart / tile fill is outlined with at least 3:1 contrast', () => {
    for (const c of chartPalettes[scheme]) expect(contrastRatio(p.outline, c)).toBeGreaterThanOrEqual(3);
    expect(contrastRatio(p.outline, p.mint)).toBeGreaterThanOrEqual(3);
  });

  it('exposes every token as a CSS variable', () => {
    expect(Object.keys(cssVariables(scheme)).sort()).toEqual(Object.keys(p).map((k) => `--${k}`).sort());
  });
});

it('light outlines are clearly visible on the cream page (cartoon look)', () => {
  expect(contrastRatio(palettes.light.outline, palettes.light.bg)).toBeGreaterThanOrEqual(7);
});

it('computes known contrast ratios', () => {
  expect(contrastRatio('0 0 0', '255 255 255')).toBeCloseTo(21, 5);
  expect(contrastRatio('255 255 255', '255 255 255')).toBeCloseTo(1, 5);
});
