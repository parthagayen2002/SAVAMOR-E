import { CircleCheck, TrendingUp } from 'lucide-react-native';
import { Text, View } from 'react-native';

import type { Runway } from '@/api/types';
import { formatShortDate } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

/** Amber warning when the current pace runs out before the cycle ends; a quiet note otherwise. */
export function RunwayAlert({ runway }: { runway: Runway }) {
  const { colors } = useTheme();
  const perDay = `${formatINR(runway.average_daily_variable_paise, { decimals: 0 })}/day`;

  if (runway.runs_out_on) {
    return (
      <View className="flex-row gap-3 rounded-2xl border border-warn/50 bg-warn/10 p-4" accessibilityRole="alert">
        <TrendingUp size={20} color={colors.warn} />
        <View className="flex-1">
          <Text className="text-[15px] font-semibold leading-5 text-warn">
            At this pace, your budget runs out on {formatShortDate(runway.runs_out_on)}
          </Text>
          <Text className="mt-1 text-sm leading-5 text-ink">
            You&apos;d be about {formatINR(runway.over_by_paise, { decimals: 0 })} over by the end of the cycle.
          </Text>
          <Text className="mt-1 text-xs text-muted">
            {runway.label} · avg {perDay}
          </Text>
        </View>
      </View>
    );
  }
  return (
    <View className="flex-row items-center gap-3 rounded-2xl border border-line bg-surface px-4 py-3">
      <CircleCheck size={18} color={colors.ok} />
      <View className="flex-1">
        <Text className="text-[15px] text-ink">
          On pace to finish with {formatINR(runway.spare_paise, { decimals: 0 })} to spare
        </Text>
        <Text className="mt-0.5 text-xs text-muted">
          {runway.label} · avg {perDay}
        </Text>
      </View>
    </View>
  );
}
