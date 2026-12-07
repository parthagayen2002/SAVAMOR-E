import { router, useFocusEffect } from 'expo-router';
import { Sparkles } from 'lucide-react-native';
import { useCallback } from 'react';
import { View } from 'react-native';

import { useDashboard } from '@/api/queries';
import type { Home } from '@/api/types';
import { useAuth } from '@/auth/AuthProvider';
import { Screen } from '@/components/Screen';
import { Reveal } from '@/components/motion';
import { TransactionRow } from '@/components/TransactionRow';
import { Button, Card, DemoBadge, SectionTitle } from '@/components/ui/primitives';
import { EmptyState, ErrorState, Skeleton } from '@/components/ui/states';
import { homeRedirect } from '@/features/account/rules';
import { BillsCard } from '@/features/home/BillsCard';
import { BudgetBar } from '@/features/home/BudgetBar';
import { MySavingsCard } from '@/features/home/MySavingsCard';
import { RunwayAlert } from '@/features/home/RunwayAlert';
import { SafeToSpendCard } from '@/features/home/SafeToSpendCard';
import { StatTiles } from '@/features/home/StatTiles';
import { greeting } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';
import { APP_NAME } from '@/constants/brand';

export default function HomeScreen() {
  const { user, isNewUser, markOnboarded, recoveryKey } = useAuth();
  const { data, error, isPending, refetch, isRefetching } = useDashboard();

  // A new recovery key is shown first, and again each time Home comes back while it still waits
  // (e.g. Android back on the key page). Then, right after sign-up, setup is walked through once.
  useFocusEffect(
    useCallback(() => {
      const to = homeRedirect({ recoveryKey, isNewUser });
      if (to === '/recovery-key') {
        router.push('/recovery-key');
      } else if (to === '/onboarding') {
        markOnboarded();
        router.push('/onboarding');
      }
    }, [recoveryKey, isNewUser, markOnboarded]),
  );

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
          body={`Tell ${APP_NAME} how much you plan to spend each month and it will work out a safe amount for every day.`}
          action={{ label: 'Set up budget', onPress: () => router.push('/onboarding') }}
        />
      </Card>
    );
  }

  const shortfall = d.warnings.find((w) => w.code === 'savings_shortfall');
  const overdue = d.bills.overdue;
  const unpaidCount = overdue.length + d.bills.upcoming.length;
  const goals = d.savings.goals;
  const savedPaise = goals.reduce((sum, g) => sum + g.saved_paise, 0);
  const avg = d.average_daily_spend_paise;

  // Order (Phase 2 review): hero → runway warning → budget bar → stat tiles → recent.
  return (
    <View className="gap-3">
      {d.safe_to_spend && (
        <Reveal order={0}>
          <SafeToSpendCard sts={d.safe_to_spend} />
        </Reveal>
      )}

      {d.runway && (
        <Reveal order={1}>
          <RunwayAlert runway={d.runway} />
        </Reveal>
      )}
      {overdue.length > 0 && (
        <Reveal order={2}>
          <BillsCard overdue={overdue} upcoming={[]} />
        </Reveal>
      )}
      {shortfall && (
        <Reveal order={2}>
          <Card className="bg-sun">
            <Text className="text-[15px] font-semibold leading-5 text-on-accent">🐷 {shortfall.message}</Text>
          </Card>
        </Reveal>
      )}

      <Reveal order={3}>
        <Card>
          <BudgetBar categories={d.category_breakdown} budgetPaise={d.budget_paise} daysLeft={d.cycle.days_left} />
        </Card>
      </Reveal>

      <Reveal order={4}>
        <StatTiles
          stats={[
            {
              label: 'Daily average',
              emoji: '📅',
              value: avg === null ? '—' : formatINR(avg, { decimals: 0 }),
              sub: avg === null ? 'from tomorrow' : 'day-to-day spend',
            },
            {
              label: 'Bills due',
              emoji: '🧾',
              value: formatINR(d.bills.unpaid_total_paise, { decimals: 0 }),
              sub: overdue.length ? `${overdue.length} overdue` : `${unpaidCount} unpaid`,
              tone: overdue.length ? 'danger' : 'ink',
              href: '/bills',
            },
            {
              label: 'Goals',
              emoji: '🎯',
              value: goals.length ? formatINR(savedPaise, { decimals: 0 }) : 'Add one',
              sub: goals.length ? `saved · ${goals.length} ${goals.length === 1 ? 'goal' : 'goals'}` : 'savings goal',
              href: '/goals',
            },
          ]}
        />
      </Reveal>

      <Reveal order={5}>
        <MySavingsCard />
      </Reveal>

      <View>
        <SectionTitle
          action={<Button title="See all" variant="ghost" className="min-h-[36px] px-0" onPress={() => router.push('/transactions')} />}>
          Recent expenses
        </SectionTitle>
        <View className="-mx-4">
          {d.recent_transactions.length ? (
            d.recent_transactions.map((e, i) => (
              <TransactionRow key={e.id} index={i} expense={e} onPress={() => router.push(`/expense/${e.id}`)} />
            ))
          ) : (
            <Text className="px-4 py-2 text-[15px] text-muted">Nothing yet. Tap + to add your first expense.</Text>
          )}
        </View>
      </View>
    </View>
  );
}

function HomeSkeleton() {
  return (
    <View className="gap-3">
      <Card className="gap-3 p-5">
        <Skeleton width="45%" />
        <Skeleton height={56} width="70%" />
        <Skeleton width="35%" />
      </Card>
      <Skeleton height={56} />
      <Card className="gap-3">
        <Skeleton width="50%" />
        <Skeleton height={14} />
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} height={18} />
        ))}
      </Card>
      <View className="flex-row gap-2.5">
        {[0, 1, 2].map((i) => (
          <View key={i} className="flex-1">
            <Skeleton height={84} />
          </View>
        ))}
      </View>
    </View>
  );
}
