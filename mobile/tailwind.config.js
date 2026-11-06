/** Cartoon theme ("Mint Pop" light / "Night Toon" dark). Colours are CSS variables (RGB triples) set per theme in src/theme/ThemeProvider.tsx, so the
 *  same class names work in both themes (light is the default). */
const token = (name) => `rgb(var(--${name}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./src/**/*.{js,jsx,ts,tsx}'],
  presets: [require('nativewind/preset')],
  // Our themes come from CSS variables (ThemeProvider), not `dark:` variants. 'class' avoids a
  // NativeWind web crash: with the default 'media', its web runtime calls colorScheme.set() once
  // the stylesheet loads and that setter throws "Cannot manually set color scheme".
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        bg: token('bg'),
        surface: token('surface'),
        raised: token('raised'),
        line: token('line'),
        outline: token('outline'),
        ink: token('ink'),
        muted: token('muted'),
        faint: token('faint'),
        accent: token('accent'),
        mint: token('mint'),
        'accent-soft': token('accent-soft'),
        'on-accent': token('on-accent'),
        pop: token('pop'),
        sun: token('sun'),
        danger: token('danger'),
        'danger-fill': token('danger-fill'),
        warn: token('warn'),
        ok: token('ok'),
        info: token('info'),
      },
      borderRadius: { xl: '14px', '2xl': '22px', '3xl': '28px' },
      borderWidth: { 3: '2.5px' },
      // Fredoka, loaded in app/_layout.tsx. Weights map to separate font files on native.
      fontFamily: {
        sans: ['Fredoka_500Medium'],
      },
    },
  },
  plugins: [],
};
