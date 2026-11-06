import { router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { useCommitments, useGoals, useSavings } from '@/api/queries';
import { Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Button, Card, ProgressBar, SectionTitle } from '@/components/ui/primitives';
import { ErrorState, Skeleton } from '@/components/ui/states';
import { PlanCard, PlanForm } from '@/features/savings/PlanCards';
import { ShareBar } from '@/features/savings/ShareBar';
import { goalsSummary, groupSavings, protection, type GroupKey } from '@/features/savings/present';
import { formatINR } from '@/lib/money';

const rupees = (p: number) => formatINR(p, { decimals: 0 });

/** Everything you've saved and how you're protected, in one place. */
export default function MySavingsScreen() {
  const savings = useSavings();
  const commitments = useCommitments();
  const goals = useGoals();
  const [adding, setAdding] = useState(false);
  const [filter, setFilter] = useState<GroupKey | null>(null);

  if (savings.isPending) {
    return (
      <View className="flex-1 gap-4 bg-bg p-4">
        <Skeleton height={130} />
        <Skeleton height={160} />
      </View>
    );
  }
  if (savings.error) return <ErrorState error={savings.error} onRetry={savings.refetch} />;

  const data = savings.data;
  const t = data.totals;
  const groups = groupSavings(data.plans);
  const shown = filter ? (groups.find((g) => g.key === filter)?.plans ?? []) : data.plans;
  const cover = protection(commitments.data, data.plans);
  const goal = goalsSummary(goals.data ?? []);

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="gap-3 p-4 pb-16" keyboardShouldPersistTaps="handled">
        <Reveal order={0}>
          <Card className="bg-accent-soft">
            <Text className="text-sm font-semibold text-muted">Total put in</Text>
            <Text className="text-4xl font-bold text-ink" accessibilityRole="header">
              {rupees(t.put_in_paise)}
            </Text>
            <Text className="mt-1 text-[15px] text-ink">
              This month <Text className="font-bold text-ink">+{rupees(t.this_cycle_paise)}</Text> · {data.fy_label}{' '}
              {rupees(t.this_fy_paise)}
            </Text>
            {t.regular_monthly_paise > 0 && (
              <Text className="mt-1 text-sm text-muted">Regular savings: {rupees(t.regular_monthly_paise)} a month</Text>
            )}
            {t.value_paise !== null && (
              <Text className="mt-1 text-sm text-muted">
                Value you entered ({t.value_known_for === 1 ? '1 plan' : `${t.value_known_for} plans`}): {rupees(t.value_paise)}
              </Text>
            )}
          </Card>
        </Reveal>

        {groups.length > 0 && (
          <Reveal order={1}>
            <Card>
              <Text className="mb-3 text-xs font-bold uppercase tracking-widest text-muted">Where it is</Text>
              <ShareBar groups={groups} selected={filter} onSelect={setFilter} />
            </Card>
          </Reveal>
        )}

        <Reveal order={2}>
          <Card className="gap-1">
            <Text className="text-xs font-bold uppercase tracking-widest text-muted">Protection</Text>
            {cover.policies > 0 ? (
              <>
                <Text className="text-lg font-bold text-ink">🛡️ {rupees(cover.insuranceCover)} insurance cover</Text>
                <Text className="text-sm text-muted">
                  {cover.policies === 1 ? '1 policy' : `${cover.policies} policies`} · premiums {rupees(cover.premiumsYearly)} a year
                </Text>
              </>
            ) : (
              <Text className="text-[15px] leading-5 text-muted">No health or term policies added yet.</Text>
            )}
            {cover.lifeCover > 0 && <Text className="text-sm text-muted">Life cover in your plans (LIC etc.): {rupees(cover.lifeCover)}</Text>}
            <Button
              title={cover.policies > 0 ? 'Manage policies' : 'Add a policy'}
              variant="ghost"
              className="mt-1 min-h-[44px]"
              onPress={() => router.push({ pathname: '/money', params: { tab: 'insurance' } })}
            />
          </Card>
        </Reveal>

        {goal.count > 0 && (
          <Reveal order={3}>
            <Card className="gap-2">
              <Text className="text-xs font-bold uppercase tracking-widest text-muted">Savings goals</Text>
              <Text className="text-[15px] text-ink">
                {rupees(goal.saved)} of {rupees(goal.target)} · {goal.count === 1 ? '1 goal' : `${goal.count} goals`}
              </Text>
              <ProgressBar value={goal.target > 0 ? goal.saved / goal.target : 0} />
              <Button title="Open goals" variant="ghost" className="min-h-[44px]" onPress={() => router.push('/goals')} />
            </Card>
          </Reveal>
        )}

        <SectionTitle>{filter ? groups.find((g) => g.key === filter)?.label ?? 'Plans' : 'Your plans'}</SectionTitle>
        {adding ? <PlanForm onDone={() => setAdding(false)} /> : <Button title="Add a savings plan" onPress={() => setAdding(true)} />}
        {shown.map((p) => (
          <PlanCard key={p.id} plan={p} />
        ))}
        {data.plans.length === 0 && !adding && (
          <Card flat className="items-center gap-2 border-dashed py-6">
            <Text allowFontScaling={false} style={{ fontSize: 40 }} accessibilityElementsHidden>
              🌱
            </Text>
            <Text className="text-center text-[15px] font-bold text-ink">Track every rupee you save</Text>
            <Text className="text-center text-sm leading-5 text-muted">
              Stocks, SIPs, LIC, FD, RD, PPF, NPS or gold. Add what you put money into, then tick it off each month.
            </Text>
          </Card>
        )}
        <Text className="mt-2 px-2 text-center text-xs leading-4 text-faint">{data.note}</Text>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
