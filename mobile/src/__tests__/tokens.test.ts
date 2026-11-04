import { chartPalettes, contrastRatio, cssVariables, palettes, type Scheme } from '@/theme/tokens';

const schemes: Scheme[] = ['dark', 'light'];

describe.each(schemes)('Midnight Mint %s palette', (scheme) => {
  const p = palettes[scheme];

  it.each(['bg', 'surface', 'raised'] as const)('ink on %s is at least 7:1', (bg) => {
    expect(contrastRatio(p.ink, p[bg])).toBeGreaterThanOrEqual(7);
  });

  it.each(['bg', 'surface', 'raised'] as const)('muted text on %s is at least 4.5:1', (bg) => {
    expect(contrastRatio(p.muted, p[bg])).toBeGreaterThanOrEqual(4.5);
  });

  it.each(['accent', 'danger', 'warn', 'ok', 'info'] as const)('%s text on surface is at least 4.5:1', (fg) => {
    expect(contrastRatio(p[fg], p.surface)).toBeGreaterThanOrEqual(4.5);
  });

  it('hero text on the accent-soft wash is readable (ink 7:1, accent and danger 4.5:1)', () => {
    expect(contrastRatio(p.ink, p['accent-soft'])).toBeGreaterThanOrEqual(7);
    expect(contrastRatio(p.accent, p['accent-soft'])).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(p.danger, p['accent-soft'])).toBeGreaterThanOrEqual(4.5);
  });

  it('button label on accent is at least 4.5:1', () => {
    expect(contrastRatio(p['on-accent'], p.accent)).toBeGreaterThanOrEqual(4.5);
  });

  it('faint (placeholders, axis labels) is at least 3:1 on surface', () => {
    expect(contrastRatio(p.faint, p.surface)).toBeGreaterThanOrEqual(3);
  });

  it('every chart colour is at least 3:1 on surface', () => {
    for (const c of chartPalettes[scheme]) expect(contrastRatio(c, p.surface)).toBeGreaterThanOrEqual(3);
  });

  it('exposes every token as a CSS variable', () => {
    expect(Object.keys(cssVariables(scheme)).sort()).toEqual(Object.keys(p).map((k) => `--${k}`).sort());
  });
});

it('computes known contrast ratios', () => {
  expect(contrastRatio('0 0 0', '255 255 255')).toBeCloseTo(21, 5);
  expect(contrastRatio('255 255 255', '255 255 255')).toBeCloseTo(1, 5);
});
