import { View } from 'react-native';

import { Pop, PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { ordinal } from '@/lib/dates';

/** Day-of-month picker: common choices as chips, plus −/+ for anything else (1–31). */
export function DayPicker({ value, onChange, label }: { value: number; onChange: (d: number) => void; label: string }) {
  const step = (delta: number) => onChange(((value - 1 + delta + 31) % 31) + 1);
  return (
    <View className="mb-4">
      <Text className="mb-2 text-sm font-medium text-muted">{label}</Text>
      <View className="flex-row items-center justify-between rounded-xl border-3 border-outline bg-raised p-1">
        <StepButton label="−" onPress={() => step(-1)} accessibilityLabel="Previous day" />
        <Pop trigger={value}>
          <Text className="text-2xl font-semibold text-ink" accessibilityLiveRegion="polite">
            {ordinal(value)}
          </Text>
        </Pop>
        <StepButton label="+" onPress={() => step(1)} accessibilityLabel="Next day" />
      </View>
      <View className="mt-2 flex-row flex-wrap gap-2">
        {[1, 5, 7, 10, 15, 25, 28].map((d) => (
          <PressableScale
            key={d}
            scaleTo={0.9}
            haptic
            onPress={() => onChange(d)}
            accessibilityRole="button"
            accessibilityState={{ selected: d === value }}
            className={`min-h-[40px] min-w-[48px] items-center justify-center rounded-full border-2 px-3 ${
              d === value ? 'border-outline bg-mint' : 'border-transparent bg-raised'
            }`}>
            <Text className={d === value ? 'font-bold text-on-accent' : 'font-semibold text-ink'}>{ordinal(d)}</Text>
          </PressableScale>
        ))}
      </View>
      {value > 28 && (
        <Text className="mt-1.5 text-xs text-faint">In shorter months this moves to the last day.</Text>
      )}
    </View>
  );
}

function StepButton({ label, onPress, accessibilityLabel }: { label: string; onPress: () => void; accessibilityLabel: string }) {
  return (
    <PressableScale
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      scaleTo={0.85}
      haptic
      className="h-12 w-14 items-center justify-center rounded-lg border-2 border-outline bg-surface">
      <Text className="text-2xl font-bold text-ink">{label}</Text>
    </PressableScale>
  );
}
