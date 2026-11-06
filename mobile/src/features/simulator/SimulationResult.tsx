import { ArrowRight } from 'lucide-react-native';
import { View } from 'react-native';

import type { Simulation } from '@/api/types';
import { Pop, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Badge, Card } from '@/components/ui/primitives';
import { formatShortDate } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

import { VERDICT_STYLE, earliestFitTitle, impactRows, probabilityLockedNote } from './present';

/** The answer: a coloured verdict sticker, then before → after rows, then the extras. */
export function SimulationResult({ sim }: { sim: Simulation }) {
  const { colors, shadow } = useTheme();
  const v = VERDICT_STYLE[sim.verdict];
  const rows = impactRows(sim);
  const locked = probabilityLockedNote(sim);
  const key = `${sim.price_paise}-${sim.planned_date}-${sim.category_id}`;

  return (
    <View className="gap-3">
      <Reveal order={0}>
        <View
          className={`rounded-3xl border-3 border-outline p-4 ${v.bg}`}
          style={shadow.card}
          accessibilityRole="summary"
          accessibilityLabel={`${v.title}. ${sim.headline}`}>
          <View className="flex-row items-center gap-3">
            <Pop trigger={key} wiggle>
              <Text allowFontScaling={false} style={{ fontSize: 40, lineHeight: 48 }} accessibilityElementsHidden>
                {v.emoji}
              </Text>
            </Pop>
            <View className="flex-1">
              <Text className={`text-2xl font-bold ${v.text}`}>{v.title}</Text>
              <Text className={`text-sm font-semibold ${v.text}`}>
                {formatINR(sim.price_paise)} · {sim.planned_date === sim.today ? 'today' : `on ${formatShortDate(sim.planned_date)}`}
              </Text>
            </View>
          </View>
          <Text className={`mt-3 text-[15px] leading-5 ${v.text}`}>{sim.headline}</Text>
          <View className="mt-3">
            <Badge label={sim.meta.label} />
          </View>
        </View>
      </Reveal>

      {rows.length > 0 && (
        <Reveal order={1}>
          <Card className="gap-4">
            <View className="flex-row items-center justify-between">
              <Text className="text-xs font-bold uppercase tracking-widest text-muted">Before → after</Text>
            </View>
            {rows.map((r) => (
              <View key={r.key} accessible accessibilityLabel={`${r.label}: ${r.before} before, ${r.after} after`}>
                <View className="flex-row items-center gap-2">
                  <Text allowFontScaling={false} style={{ fontSize: 16 }} accessibilityElementsHidden>
                    {r.emoji}
                  </Text>
                  <Text className="flex-1 text-sm font-bold text-ink">{r.label}</Text>
                </View>
                <View className="mt-1.5 flex-row items-center gap-2 pl-7">
                  <Text className="text-base font-semibold text-muted">{r.before}</Text>
                  <ArrowRight size={16} color={colors.muted} strokeWidth={2.6} />
                  <View className={`rounded-lg border-2 border-outline px-2 py-0.5 ${r.worse ? 'bg-danger-fill' : 'bg-raised'}`}>
                    <Text className={`text-base font-bold ${r.worse ? 'text-danger' : 'text-ink'}`}>{r.after}</Text>
                  </View>
                </View>
                {r.note && <Text className="mt-1 pl-7 text-xs text-faint">{r.note}</Text>}
              </View>
            ))}
            {locked && <Text className="text-xs text-muted">🔒 {locked}</Text>}
          </Card>
        </Reveal>
      )}

      <Reveal order={2}>
        <View className="flex-row gap-2.5">
          <Card className="flex-1">
            <Text className="text-xs font-bold text-muted">📆 When it fits</Text>
            <Text className="mt-1 text-lg font-bold text-ink">{earliestFitTitle(sim)}</Text>
            <Text className="mt-1 text-xs leading-4 text-muted">{sim.earliest_fit.message}</Text>
          </Card>
          {sim.food_days && (
            <Card className="flex-1">
              <Text className="text-xs font-bold text-muted">🍛 In days of food</Text>
              <Text className="mt-1 text-lg font-bold text-ink">
                {sim.food_days.days.toLocaleString('en-IN')} {sim.food_days.days === 1 ? 'day' : 'days'}
              </Text>
              <Text className="mt-1 text-xs leading-4 text-muted">
                You spend about {formatINR(sim.food_days.average_daily_food_paise, { decimals: 0 })} a day on food
                (last {sim.food_days.based_on_days} days).
              </Text>
            </Card>
          )}
        </View>
      </Reveal>

      <Text className="px-1 text-xs leading-4 text-faint">
        {sim.disclaimer} Nothing is saved: this is only a what-if.
      </Text>
    </View>
  );
}
