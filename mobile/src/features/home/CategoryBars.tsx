import { View } from 'react-native';

import type { CategorySpend } from '@/api/types';
import { Art } from '@/components/Art';
import { ProgressBar } from '@/components/ui/primitives';
import { formatINR } from '@/lib/money';
import { categoryVisual } from '@/lib/visuals';
import { Text } from '@/components/Text';

/**
 * Spend per category this cycle. With a limit, the bar shows progress toward it (amber ≥ 80%,
 * red over); without one, the bar shows the category's share of total spending.
 */
export function CategoryBars({ items, max = 5 }: { items: CategorySpend[]; max?: number }) {
  if (!items.length) return <Text className="py-2 text-[15px] text-muted">No spending yet this cycle.</Text>;
  return (
    <View className="gap-4">
      {items.slice(0, max).map((c) => {
        const ratio = c.limit_paise ? c.spent_paise / c.limit_paise : c.share_of_spent;
        const tone = c.over_limit ? 'danger' : c.limit_paise && ratio >= 0.8 ? 'warn' : 'accent';
        return (
          <View key={c.category_id} className="flex-row items-center gap-3">
            <Art visual={categoryVisual(c.name, c.icon)} size={40} />
            <View className="flex-1 gap-1.5">
              <View className="flex-row justify-between">
                <Text className="text-[15px] text-ink">{c.name}</Text>
                <Text className={`text-[15px] font-medium ${c.over_limit ? 'text-danger' : 'text-ink'}`}>
                  {formatINR(c.spent_paise, { decimals: 0 })}
                  {c.limit_paise ? (
                    <Text className="font-normal text-muted"> / {formatINR(c.limit_paise, { decimals: 0 })}</Text>
                  ) : null}
                </Text>
              </View>
              <ProgressBar value={ratio} tone={tone} />
            </View>
          </View>
        );
      })}
    </View>
  );
}
