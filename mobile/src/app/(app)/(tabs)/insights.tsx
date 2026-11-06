import { useState } from 'react';
import { View } from 'react-native';

import { useCategoryTotals, useCompare, useForecast, useInsights, useLeaderboard } from '@/api/queries';
import { Screen } from '@/components/Screen';
import { Text } from '@/components/Text';
import { Card, SectionTitle, Segmented } from '@/components/ui/primitives';
import { ErrorState, Skeleton } from '@/components/ui/states';
import { CategoryBars } from '@/features/home/CategoryBars';
import { CompareChartView } from '@/features/insights/CompareChartView';
import { ForecastPanel } from '@/features/insights/ForecastPanel';
import { HeatmapPanel } from '@/features/heatmap/HeatmapPanel';
import { InsightsPanel } from '@/features/insights/InsightsPanel';
import { formatINR } from '@/lib/money';

type Tab = 'insights' | 'forecast' | 'overview' | 'heatmap';

export default function InsightsScreen() {
  const [tab, setTab] = useState<Tab>('insights');
  const compare = useCompare();
  const categories = useCategoryTotals();
  const forecast = useForecast();
  const board = useLeaderboard();
  const insights = useInsights();
  const queries = { insights: [insights], forecast: [forecast, board], overview: [compare, categories], heatmap: [] }[tab];

  return (
    <Screen
      title="Insights"
      refreshing={queries.some((q) => q.isRefetching)}
      onRefresh={() => queries.forEach((q) => q.refetch())}>
      <Segmented<Tab>
        value={tab}
        onChange={setTab}
        options={[
          { value: 'insights', label: 'Insights' },
          { value: 'forecast', label: 'Forecast' },
          { value: 'overview', label: 'Overview' },
          { value: 'heatmap', label: 'Heatmap' },
        ]}
      />
      {tab === 'insights' && <InsightsPanel />}
      {tab === 'forecast' && <ForecastPanel />}
      {tab === 'heatmap' && <HeatmapPanel />}
      {tab === 'overview' && (
        <View>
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
        </View>
      )}
    </Screen>
  );
}
