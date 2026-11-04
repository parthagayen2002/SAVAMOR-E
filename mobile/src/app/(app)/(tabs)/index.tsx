import { router } from 'expo-router';
import { Sparkles } from 'lucide-react-native';
import { useEffect } from 'react';
import { Text, View } from 'react-native';

import { useDashboard } from '@/api/queries';
import type { Home } from '@/api/types';
import { useAuth } from '@/auth/AuthProvider';
import { Screen } from '@/components/Screen';
import { TransactionRow } from '@/components/TransactionRow';
import { Button, Card, DemoBadge, ProgressBar, SectionTitle } from '@/components/ui/primitives';
import { EmptyState, ErrorState, Skeleton } from '@/components/ui/states';
import { BillsCard } from '@/features/home/BillsCard';
import { CategoryBars } from '@/features/home/CategoryBars';
import { SafeToSpendCard } from '@/features/home/SafeToSpendCard';
import { formatShortDate, greeting } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

export default function HomeScreen() {
  const { user, isNewUser, markOnboarded } = useAuth();
  const { data, error, isPending, refetch, isRefetching } = useDashboard();

  // Right after registration, walk the user through setup once.
  useEffect(() => {
    if (isNewUser) {
      markOnboarded();
      router.push('/onboarding');
    }
  }, [isNewUser, markOnboarded]);

  const name = user?.display_name?.split(' ')[0];
  return (
    <Screen refreshing={isRefetching} onRefresh={refetch}>
      <View className="flex-row items-center justify-between pb-4 pt-3">
        <Text className="text-2xl font-bold text-ink" accessibilityRole="header">
          {greeting()}
          {name ? `, ${name}` : ''}
        </Text>
        {data?.has_synthetic_data && <DemoBadge />}
      </View>
      {isPending ? <HomeSkeleton /> : error ? <ErrorState error={error} onRetry={refetch} /> : <HomeBody d={data} />}
    </Screen>
  );
}

function HomeBody({ d }: { d: Home }) {
  const { colors } = useTheme();
  if (d.budget_paise === null) {
    return (
      <Card>
        <EmptyState
          icon={<Sparkles color={colors.accent} size={26} />}
          title="Set your monthly budget"
          body="Tell SpendAhead how much you plan to spend each month and it will work out a safe amount for every day."
          action={{ label: 'Set up budget', onPress: () => router.push('/onboarding') }}
        />
      </Card>
    );
  }

  const spentRatio = d.budget_paise ? d.spent_paise / d.budget_paise : 0;
  const shortfall = d.warnings.find((w) => w.code === 'savings_shortfall');

  return (
    <View>
      {d.safe_to_spend && <SafeToSpendCard sts={d.safe_to_spend} />}

      <Card className="mt-3">
        <View className="flex-row items-end justify-between">
          <View>
            <Text className="text-sm text-muted">Spent this cycle</Text>
            <Text className="mt-0.5 text-xl font-semibold text-ink">
              {formatINR(d.spent_paise, { decimals: 0 })}
              <Text className="text-base font-normal text-muted"> of {formatINR(d.budget_paise, { decimals: 0 })}</Text>
            </Text>
          </View>
          <Text className="text-sm text-muted">{d.cycle.days_left} days left</Text>
        </View>
        <View className="mt-3">
          <ProgressBar value={spentRatio} tone={spentRatio > 1 ? 'danger' : spentRatio > 0.85 ? 'warn' : 'accent'} />
        </View>
        {d.runway && (
          <View className="mt-3">
            <Text className="text-[15px] text-ink">
              {d.runway.runs_out_on
                ? `At this pace, your budget runs out on ${formatShortDate(d.runway.runs_out_on)}.`
                : `At this pace, you'll finish with ${formatINR(d.runway.spare_paise, { decimals: 0 })} to spare.`}
            </Text>
            <Text className="mt-0.5 text-xs text-faint">
              {d.runway.label} · avg {formatINR(d.runway.average_daily_variable_paise, { decimals: 0 })}/day
            </Text>
          </View>
        )}
      </Card>

      {shortfall && (
        <Card className="mt-3 border-warn/50">
          <Text className="text-[15px] leading-5 text-warn">{shortfall.message}</Text>
        </Card>
      )}

      {(d.bills.overdue.length > 0 || d.bills.upcoming.length > 0) && (
        <>
          <SectionTitle>Bills this cycle</SectionTitle>
          <BillsCard overdue={d.bills.overdue} upcoming={d.bills.upcoming} />
        </>
      )}

      <SectionTitle>Where it went</SectionTitle>
      <Card>
        <CategoryBars items={d.category_breakdown} />
      </Card>

      {d.savings.goals.length > 0 && (
        <>
          <SectionTitle action={<Button title="Goals" variant="ghost" className="min-h-[36px] px-0" onPress={() => router.push('/goals')} />}>
            Savings goals
          </SectionTitle>
          <Card className="gap-4">
            {d.savings.goals.slice(0, 3).map((g) => (
              <View key={g.id} className="gap-1.5">
                <View className="flex-row justify-between">
                  <Text className="text-[15px] text-ink">{g.name}</Text>
                  <Text className="text-[15px] text-muted">
                    {formatINR(g.saved_paise, { decimals: 0 })} / {formatINR(g.target_paise, { decimals: 0 })}
                  </Text>
                </View>
                <ProgressBar value={g.progress} />
              </View>
            ))}
          </Card>
        </>
      )}

      <SectionTitle
        action={<Button title="See all" variant="ghost" className="min-h-[36px] px-0" onPress={() => router.push('/transactions')} />}>
        Recent
      </SectionTitle>
      <View className="-mx-4">
        {d.recent_transactions.length ? (
          d.recent_transactions.map((e) => (
            <TransactionRow key={e.id} expense={e} onPress={() => router.push(`/expense/${e.id}`)} />
          ))
        ) : (
          <Text className="px-4 py-2 text-[15px] text-muted">Nothing yet. Tap + to add your first expense.</Text>
        )}
      </View>
    </View>
  );
}

function HomeSkeleton() {
  return (
    <View className="gap-3">
      <Card className="gap-3">
        <Skeleton width="45%" />
        <Skeleton height={48} width="65%" />
        <Skeleton width="35%" />
      </Card>
      <Card className="gap-3">
        <Skeleton width="50%" />
        <Skeleton height={8} />
        <Skeleton width="80%" />
      </Card>
      <Card className="gap-4">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} height={28} />
        ))}
      </Card>
    </View>
  );
}
