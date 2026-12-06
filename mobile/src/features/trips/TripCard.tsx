/** One trip on the Trips tab: its dates, how much of its own budget is spent and what's left. */
import { View } from 'react-native';

import type { Trip } from '@/api/types';
import { PressableScale, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Card, ProgressBar } from '@/components/ui/primitives';
import { formatINR } from '@/lib/money';

import { leftLabel, tripDates } from './present';

/** At this share of the budget spent the bar turns amber; past the budget it turns red. */
const NEAR_BUDGET = 0.8;

export function TripCard({ trip, onPress, index }: { trip: Trip; onPress: () => void; index: number }) {
  const share = trip.spent_paise / trip.budget_paise;
  const tone = trip.left_paise < 0 ? 'danger' : share >= NEAR_BUDGET ? 'warn' : 'accent';
  const dates = tripDates(trip.start_date, trip.end_date, new Date().getFullYear());
  const days = `${trip.days} ${trip.days === 1 ? 'day' : 'days'}`;
  const left = leftLabel(trip.left_paise);
  return (
    <Reveal order={index}>
      <PressableScale
        scaleTo={0.97}
        haptic
        onPress={onPress}
        accessibilityRole="button"
        accessibilityLabel={`${trip.name}, ${dates}, ${left}`}
        accessibilityHint="Open trip">
        <Card className="gap-2">
          <View>
            <Text className="text-base font-bold text-ink">{trip.name}</Text>
            <Text className="text-sm text-muted">
              {[dates, days, trip.destination].filter(Boolean).join(' · ')}
            </Text>
          </View>
          <ProgressBar value={share} tone={tone} />
          <View className="flex-row items-center justify-between">
            <Text className="text-sm text-muted">
              {formatINR(trip.spent_paise, { decimals: 0 })} of {formatINR(trip.budget_paise, { decimals: 0 })}
            </Text>
            <Text className={`text-sm font-semibold ${trip.left_paise < 0 ? 'text-danger' : 'text-ink'}`}>{left}</Text>
          </View>
        </Card>
      </PressableScale>
    </Reveal>
  );
}
