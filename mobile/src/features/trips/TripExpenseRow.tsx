/** One trip expense: its kind's picture, the note (or the kind) and the amount. Swipe to delete,
 *  the same way as a row on Spends. */
import { Trash2 } from 'lucide-react-native';
import { useRef } from 'react';
import { View } from 'react-native';
import ReanimatedSwipeable, { type SwipeableMethods } from 'react-native-gesture-handler/ReanimatedSwipeable';

import type { TripExpense } from '@/api/types';
import { Art } from '@/components/Art';
import { PressableScale, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { formatShortDate } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

import { kindVisual } from './present';

export function TripExpenseRow({
  expense,
  onPress,
  onDelete,
  index,
  showDay = false,
}: {
  expense: TripExpense;
  onPress?: () => void;
  onDelete?: () => void;
  /** Position in a freshly shown list: the first rows slide in one after another. */
  index?: number;
  /** Before / after the trip, where the section isn't one day. */
  showDay?: boolean;
}) {
  const { colors } = useTheme();
  const swipe = useRef<SwipeableMethods>(null);
  const title = expense.note || expense.kind_name;
  const details = [
    expense.note ? expense.kind_name : null,
    showDay ? formatShortDate(expense.day, new Date().getFullYear()) : null,
  ]
    .filter(Boolean)
    .join(' · ');
  const amount = formatINR(expense.amount_paise);
  const visual = kindVisual({
    kind_id: expense.custom_kind_id ?? expense.kind,
    emoji: expense.kind_emoji,
    name: expense.kind_name,
  });

  const row = (
    <PressableScale
      scaleTo={0.97}
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={[title, amount, details].filter(Boolean).join(', ')}
      accessibilityHint={onDelete ? 'Swipe left to delete' : undefined}
      className="min-h-[64px] flex-row items-center gap-3 bg-bg px-4 py-2.5">
      <Art visual={visual} />
      <View className="flex-1">
        <Text className="text-base text-ink" numberOfLines={1}>
          {title}
        </Text>
        {details ? (
          <Text className="mt-0.5 text-sm text-muted" numberOfLines={1}>
            {details}
          </Text>
        ) : null}
      </View>
      <Text className="text-base font-semibold text-ink">{amount}</Text>
    </PressableScale>
  );

  const animate = (node: React.ReactElement) =>
    index === undefined || index > 12 ? node : <Reveal order={index}>{node}</Reveal>;

  if (!onDelete) return animate(row);
  return animate(
    <ReanimatedSwipeable
      ref={swipe}
      friction={1.5}
      rightThreshold={60}
      overshootRight={false}
      onSwipeableOpen={() => {
        swipe.current?.close();
        onDelete();
      }}
      renderRightActions={() => (
        <View className="w-24 items-center justify-center bg-danger">
          <Trash2 color={colors.bg} size={22} />
          <Text className="mt-1 text-xs font-semibold text-bg">Delete</Text>
        </View>
      )}>
      {row}
    </ReanimatedSwipeable>,
  );
}
