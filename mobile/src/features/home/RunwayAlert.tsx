import { View } from 'react-native';

import type { Runway } from '@/api/types';
import { Text } from '@/components/Text';
import { formatShortDate } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

/** Yellow sticker warning when the current pace runs out before the cycle ends; a calm card otherwise. */
export function RunwayAlert({ runway }: { runway: Runway }) {
  const { shadow } = useTheme();
  const perDay = `${formatINR(runway.average_daily_variable_paise, { decimals: 0 })}/day`;

  if (runway.runs_out_on) {
    return (
      <View
        className="flex-row gap-3 rounded-2xl border-3 border-outline bg-sun p-4"
        style={shadow.card}
        accessibilityRole="alert">
        <Emoji>📉</Emoji>
        <View className="flex-1">
          <Text className="text-[15px] font-bold leading-5 text-on-accent">
            At this pace, your budget runs out on {formatShortDate(runway.runs_out_on)}
          </Text>
          <Text className="mt-1 text-sm leading-5 text-on-accent">
            You&apos;d be about {formatINR(runway.over_by_paise, { decimals: 0 })} over by the end of the cycle.
          </Text>
          <Text className="mt-1 text-xs font-semibold text-on-accent">
            {runway.label} · avg {perDay}
          </Text>
        </View>
      </View>
    );
  }
  return (
    <View className="flex-row items-center gap-3 rounded-2xl border-3 border-outline bg-surface px-4 py-3" style={shadow.card}>
      <Emoji>✅</Emoji>
      <View className="flex-1">
        <Text className="text-[15px] font-bold text-ink">
          On pace to finish with {formatINR(runway.spare_paise, { decimals: 0 })} to spare
        </Text>
        <Text className="mt-0.5 text-xs text-muted">
          {runway.label} · avg {perDay}
        </Text>
      </View>
    </View>
  );
}

function Emoji({ children }: { children: string }) {
  return (
    <Text allowFontScaling={false} style={{ fontSize: 22, lineHeight: 28 }} accessibilityElementsHidden>
      {children}
    </Text>
  );
}
