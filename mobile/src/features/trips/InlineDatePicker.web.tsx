/** Web: DateTimePicker renders nothing in a browser, so this is the browser's own date input,
 *  in the same outlined box as TextField. */
import { View } from 'react-native';

import { FONT } from '@/theme/fonts';
import { useTheme } from '@/theme/ThemeProvider';

import type { InlineDatePickerProps } from './InlineDatePicker';

/** Tailwind's text-base, the size TextField's input uses. */
const TEXT_BASE = 16;

export function InlineDatePicker({ value, label, min, max, onPick }: InlineDatePickerProps) {
  const { colors, scheme } = useTheme();
  return (
    <View className="mb-4 min-h-[54px] flex-row items-center rounded-xl border-3 border-outline bg-surface px-4">
      <input
        type="date"
        value={value}
        min={min}
        max={max}
        aria-label={label}
        onChange={(e) => onPick(e.target.value || null)}
        style={{
          flex: 1,
          minWidth: 0,
          border: 'none',
          outline: 'none',
          background: 'transparent',
          color: colors.ink,
          colorScheme: scheme, // the app's own theme, not the device's
          fontFamily: FONT.medium,
          fontSize: TEXT_BASE,
        }}
      />
    </View>
  );
}
