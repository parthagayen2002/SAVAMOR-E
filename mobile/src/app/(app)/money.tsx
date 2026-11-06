import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { useCommitments, useDashboard, useSavings } from '@/api/queries';
import { Text } from '@/components/Text';
import { Button, Card, Segmented } from '@/components/ui/primitives';
import { ErrorState, Skeleton } from '@/components/ui/states';
import { EmiSection, InsuranceSection } from '@/features/money/CommitmentSections';
import { monthlyMap } from '@/features/money/present';
import { toISODate } from '@/lib/dates';
import { formatINR } from '@/lib/money';

type Tab = 'emis' | 'insurance';
const rupees = (p: number) => formatINR(p, { decimals: 0 });

/** EMIs and insurance, with what they (and regular savings) add up to each month. */
export default function MoneyScreen() {
  const params = useLocalSearchParams<{ tab?: string }>();
  const commitments = useCommitments();
  const savings = useSavings();
  const dashboard = useDashboard();
  const [tab, setTab] = useState<Tab>(params.tab === 'insurance' ? 'insurance' : 'emis');
  const today = dashboard.data?.cycle.today ?? toISODate(new Date());
  const map = monthlyMap(commitments.data, savings.data);

  const loading = commitments.isPending || savings.isPending;
  const error = commitments.error ?? savings.error;

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="gap-3 p-4 pb-16" keyboardShouldPersistTaps="handled">
        <Card>
          <Text className="text-xs font-bold uppercase tracking-widest text-muted">Each month</Text>
          <View className="mt-2 flex-row gap-2">
            <Tile emoji="🏦" label="EMIs" value={rupees(map.emis)} />
            <Tile emoji="🛡️" label="Insurance" value={rupees(map.insurance)} />
            <Tile emoji="🌱" label="Savings" value={rupees(map.savings)} />
          </View>
          <Text className="mt-3 text-xs leading-4 text-faint">
            EMIs and premiums are kept aside like bills before your safe-to-spend. Savings sit outside your spending
            budget. Insurance is the yearly premium spread over 12 months.
          </Text>
        </Card>

        <Segmented<Tab>
          value={tab}
          onChange={setTab}
          options={[
            { value: 'emis', label: 'EMIs' },
            { value: 'insurance', label: 'Insurance' },
          ]}
        />

        {loading ? (
          <View className="gap-3">
            <Skeleton height={100} />
            <Skeleton height={140} />
          </View>
        ) : error ? (
          <ErrorState
            error={error}
            onRetry={() => {
              commitments.refetch();
              savings.refetch();
            }}
          />
        ) : tab === 'emis' ? (
          <EmiSection data={commitments.data!} today={today} />
        ) : (
          <InsuranceSection data={commitments.data!} today={today} />
        )}

        <Button title="Savings & investments → My savings" variant="ghost" onPress={() => router.push('/savings')} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

function Tile({ emoji, label, value }: { emoji: string; label: string; value: string }) {
  return (
    <View className="flex-1 items-center rounded-xl border-2 border-outline bg-raised px-1 py-2" accessible accessibilityLabel={`${label}: ${value} a month`}>
      <Text allowFontScaling={false} style={{ fontSize: 20 }} accessibilityElementsHidden>
        {emoji}
      </Text>
      <Text className="text-xs font-semibold text-muted">{label}</Text>
      <Text className="text-sm font-bold text-ink" numberOfLines={1} adjustsFontSizeToFit>
        {value}
      </Text>
    </View>
  );
}
