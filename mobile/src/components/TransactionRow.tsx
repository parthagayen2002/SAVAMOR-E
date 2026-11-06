import { Trash2 } from 'lucide-react-native';
import { useRef } from 'react';
import { View } from 'react-native';
import ReanimatedSwipeable, {
  type SwipeableMethods,
} from 'react-native-gesture-handler/ReanimatedSwipeable';

import type { Expense } from '@/api/types';
import { formatTime } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { expenseVisual } from '@/lib/visuals';
import { useTheme } from '@/theme/ThemeProvider';

import { Art } from './Art';
import { PressableScale, Reveal } from './motion';
import { Text } from './Text';
import { Badge } from './ui/primitives';

export function TransactionRow({
  expense,
  onPress,
  onDelete,
  index,
}: {
  expense: Expense;
  onPress?: () => void;
  onDelete?: () => void;
  /** Position in a freshly shown list: the first rows slide in one after another. */
  index?: number;
}) {
  const { colors } = useTheme();
  const swipe = useRef<SwipeableMethods>(null);
  const title = expense.merchant || expense.note || expense.category_name;
  const details = [
    expense.category_name,
    expense.time_known ? formatTime(expense.spent_at) : null,
    expense.kind === 'committed' ? 'Bill' : expense.kind === 'one_off' ? 'One-off' : null,
  ]
    .filter(Boolean)
    .join(' · ');

  const row = (
    <PressableScale
      scaleTo={0.97}
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={`${title}, ${formatINR(expense.amount_paise)}, ${details}`}
      accessibilityHint={onDelete ? 'Swipe left to delete' : undefined}
      className="min-h-[64px] flex-row items-center gap-3 bg-bg px-4 py-2.5">
      <Art visual={expenseVisual(expense)} />
      <View className="flex-1">
        <Text className="text-base text-ink" numberOfLines={1}>
          {title}
        </Text>
        <View className="mt-0.5 flex-row items-center gap-2">
          <Text className="text-sm text-muted" numberOfLines={1}>
            {details}
          </Text>
          {expense.is_synthetic && <Badge label="Demo" tone="warn" />}
        </View>
      </View>
      <Text className="text-base font-semibold text-ink">{formatINR(expense.amount_paise)}</Text>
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

