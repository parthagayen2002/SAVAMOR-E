import { View } from 'react-native';

import { useForecast, useLeaderboard } from '@/api/queries';
import { Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Badge, Card, ProgressBar, SectionTitle } from '@/components/ui/primitives';
import { ErrorState, Skeleton } from '@/components/ui/states';

import { FanChartView } from './FanChartView';
import { boardIntro, boardRows, forecastSummary } from './present';

export function ForecastPanel() {
  const forecast = useForecast();
  const board = useLeaderboard();

  return (
    <View>
      <SectionTitle>This cycle&apos;s total</SectionTitle>
      {forecast.isPending ? (
        <Card>
          <Skeleton height={260} />
        </Card>
      ) : forecast.error ? (
        <Card>
          <ErrorState error={forecast.error} onRetry={forecast.refetch} />
        </Card>
      ) : (
        <ForecastCard />
      )}

      <SectionTitle>Which forecast fits you best</SectionTitle>
      {board.isPending ? (
        <Card>
          <Skeleton height={220} />
        </Card>
      ) : board.error ? (
        <Card>
          <ErrorState error={board.error} onRetry={board.refetch} />
        </Card>
      ) : (
        <Reveal order={1}>
          <Card className="gap-3">
            <Text className="text-sm leading-5 text-muted">{boardIntro(board.data)}</Text>
            {board.data.meta.note && (
              <Text className="text-sm font-semibold leading-5 text-ink">💡 {board.data.meta.note}</Text>
            )}
            {boardRows(board.data).map((r) => (
              <View
                key={r.key}
                className={`rounded-xl border-2 p-3 ${r.selected ? 'border-outline bg-mint' : 'border-line bg-raised'}`}
                accessible
                accessibilityLabel={`${r.rank} ${r.name}, average error ${r.error}${r.selected ? ', used for you' : ''}`}>
                <View className="flex-row items-center gap-2">
                  <Text className={`w-8 text-sm font-bold ${r.selected ? 'text-on-accent' : 'text-muted'}`}>{r.rank}</Text>
                  <Text className={`flex-1 text-[15px] font-bold ${r.selected ? 'text-on-accent' : 'text-ink'}`} numberOfLines={1}>
                    {r.name}
                  </Text>
                  <Text className={`text-sm font-bold ${r.selected ? 'text-on-accent' : 'text-ink'}`}>{r.error}</Text>
                </View>
                {!r.failed && (
                  <View className="ml-8 mt-2">
                    <ProgressBar value={r.bar} tone={r.selected ? 'accent' : 'warn'} />
                  </View>
                )}
                <Text className={`ml-8 mt-1.5 text-xs leading-4 ${r.selected ? 'text-on-accent' : 'text-muted'}`} numberOfLines={2}>
                  {r.description}
                </Text>
                {r.tags.length > 0 && (
                  <Text className={`ml-8 mt-1 text-xs font-semibold ${r.selected ? 'text-on-accent' : 'text-ink'}`}>
                    {r.tags.join(' · ')}
                  </Text>
                )}
              </View>
            ))}
            {board.data.backtest && (
              <Text className="text-xs leading-4 text-faint">
                Error = average miss on the {board.data.backtest.horizon_days}-day total. &quot;Range held&quot; = how
                often the real total landed inside the likely range (aim: 80%).
              </Text>
            )}
          </Card>
        </Reveal>
      )}
    </View>
  );
}

function ForecastCard() {
  const { data } = useForecast();
  if (!data) return null;
  const s = forecastSummary(data);
  return (
    <Reveal order={0}>
      <Card className="gap-3">
        <Badge label={data.meta.label} tone={data.meta.tier === 0 ? 'warn' : 'neutral'} />
        <View>
          <Text className="text-xs font-bold text-muted">{s.range ? 'Expected total' : 'At this pace'}</Text>
          <Text className="text-3xl font-bold text-ink">{s.headline}</Text>
          {s.sub && <Text className="text-sm font-semibold text-muted">{s.sub}</Text>}
          {s.range && <Text className="mt-1 text-sm text-ink">Likely between {s.range}</Text>}
        </View>

        {s.chance && (
          <View className="rounded-xl border-2 border-outline bg-bg p-3">
            <View className="flex-row items-baseline justify-between">
              <Text className="text-sm font-bold text-ink">🎲 Chance of going over budget</Text>
              <Text className={`text-xl font-bold ${s.chance.tone === 'danger' ? 'text-danger' : s.chance.tone === 'warn' ? 'text-warn' : 'text-ink'}`}>
                {s.chance.text}
              </Text>
            </View>
            <View className="mt-2">
              <ProgressBar value={s.chance.value} tone={s.chance.tone} />
            </View>
            {s.runway && <Text className="mt-2 text-xs leading-4 text-muted">📅 {s.runway}</Text>}
          </View>
        )}

        {data.range && <FanChartView data={data} />}
        {s.locked && <Text className="text-sm leading-5 text-muted">🔒 {s.locked}</Text>}
        {data.meta.note && !s.locked && <Text className="text-xs leading-4 text-muted">{data.meta.note}</Text>}
        <Text className="text-xs leading-4 text-faint">
          {data.range ? `${data.range.note} ` : ''}
          {data.disclaimer}
        </Text>
      </Card>
    </Reveal>
  );
}
