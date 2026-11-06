import { View } from 'react-native';

import { Text } from '@/components/Text';
import type { Visual } from '@/lib/visuals';
import { useTheme } from '@/theme/ThemeProvider';

/**
 * A picture tile: the expense's emoji on an outlined pastel sticker in its colour (lib/visuals.ts).
 * Decorative only: screen readers read the row's text instead.
 */
export function Art({ visual, size = 44 }: { visual: Visual; size?: number }) {
  const { chartAlpha, colors, scheme, shadow } = useTheme();
  return (
    <View
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      style={[
        {
          width: size,
          height: size,
          borderRadius: Math.round(size * 0.32),
          // Pastel version of the picture's colour, outlined like a sticker.
          backgroundColor: chartAlpha(visual.tint, scheme === 'light' ? 0.38 : 0.5),
          borderWidth: 2,
          borderColor: colors.outline,
          alignItems: 'center',
          justifyContent: 'center',
        },
        shadow.small,
      ]}>
      <Text allowFontScaling={false} style={{ fontSize: Math.round(size * 0.5), lineHeight: Math.round(size * 0.64) }}>
        {visual.emoji}
      </Text>
    </View>
  );
}
