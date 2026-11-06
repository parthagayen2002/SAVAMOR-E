import { Text, View } from 'react-native';

import type { Visual } from '@/lib/visuals';
import { useTheme } from '@/theme/ThemeProvider';

/**
 * A picture tile: the expense's emoji on a soft tile in its colour (see lib/visuals.ts).
 * Decorative only: screen readers read the row's text instead.
 */
export function Art({ visual, size = 44 }: { visual: Visual; size?: number }) {
  const { chartAlpha } = useTheme();
  return (
    <View
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      style={{
        width: size,
        height: size,
        borderRadius: Math.round(size * 0.32),
        backgroundColor: chartAlpha(visual.tint, 0.16),
        borderWidth: 1,
        borderColor: chartAlpha(visual.tint, 0.3),
        alignItems: 'center',
        justifyContent: 'center',
      }}>
      <Text allowFontScaling={false} style={{ fontSize: Math.round(size * 0.5), lineHeight: Math.round(size * 0.64) }}>
        {visual.emoji}
      </Text>
    </View>
  );
}
