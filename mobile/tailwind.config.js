/** "Midnight Mint" theme. Colours are CSS variables (RGB triples) set per theme in src/theme/ThemeProvider.tsx, so the
 *  same class names work in dark (default) and light mode. */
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
        ink: token('ink'),
        muted: token('muted'),
        faint: token('faint'),
        accent: token('accent'),
        'accent-soft': token('accent-soft'),
        'on-accent': token('on-accent'),
        danger: token('danger'),
        warn: token('warn'),
        ok: token('ok'),
        info: token('info'),
      },
      borderRadius: { xl: '14px', '2xl': '20px' },
    },
  },
  plugins: [],
};
