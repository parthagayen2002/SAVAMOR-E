import { Sparkles } from 'lucide-react-native';
import { View } from 'react-native';

import { useCategoryTotals, useCompare } from '@/api/queries';
import { Screen } from '@/components/Screen';
import { Card, SectionTitle } from '@/components/ui/primitives';
import { ErrorState, Skeleton } from '@/components/ui/states';
import { CategoryBars } from '@/features/home/CategoryBars';
import { CompareChartView } from '@/features/insights/CompareChartView';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';

export default function InsightsScreen() {
  const compare = useCompare();
  const categories = useCategoryTotals();
  const { colors } = useTheme();
  const refreshing = compare.isRefetching || categories.isRefetching;

  return (
    <Screen
      title="Insights"
      refreshing={refreshing}
      onRefresh={() => {
        compare.refetch();
        categories.refetch();
      }}>
      <SectionTitle>This cycle vs last</SectionTitle>
      <Card>
        {compare.isPending ? (
          <Skeleton height={200} />
        ) : compare.error ? (
          <ErrorState error={compare.error} onRetry={compare.refetch} />
        ) : (
          <>
            <Text className="text-[15px] leading-5 text-ink">
              {compare.data.previous_paise === 0
                ? `You've spent ${formatINR(compare.data.current_paise, { decimals: 0 })} so far this cycle.`
                : `By day ${compare.data.day_of_cycle} you've spent ${formatINR(compare.data.current_paise, { decimals: 0 })}, ` +
                  `${compare.data.change_paise >= 0 ? 'up' : 'down'} ${formatINR(Math.abs(compare.data.change_paise), { decimals: 0 })} ` +
                  `on the same point last cycle.`}
            </Text>
            <Text className="mb-3 mt-1 text-xs text-faint">Compared day-for-day, so mid-month numbers are fair.</Text>
            <CompareChartView data={compare.data} />
          </>
        )}
      </Card>

      <SectionTitle>By category this cycle</SectionTitle>
      <Card>
        {categories.isPending ? (
          <View className="gap-3">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} height={28} />
            ))}
          </View>
        ) : categories.error ? (
          <ErrorState error={categories.error} onRetry={categories.refetch} />
        ) : (
          <CategoryBars items={categories.data.categories} max={12} />
        )}
      </Card>

      <Card className="mt-6 flex-row items-start gap-3">
        <Sparkles size={20} color={colors.accent} />
        <Text className="flex-1 text-sm leading-5 text-muted">
          Forecasts, overrun chances and explained insights arrive in Phase 3. They&apos;ll always show how
          much history they&apos;re based on.
        </Text>
      </Card>
    </Screen>
  );
}
