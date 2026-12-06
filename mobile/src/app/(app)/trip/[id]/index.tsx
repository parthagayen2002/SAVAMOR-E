import { router, Stack, useLocalSearchParams, type Href } from 'expo-router';
import { Pencil, ReceiptText } from 'lucide-react-native';
import { ScrollView, View } from 'react-native';

import { useDeleteTripExpense, useRestoreTripExpense, useTrip } from '@/api/queries';
import type { TripExpense } from '@/api/types';
import { Art } from '@/components/Art';
import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { Button, Card, ProgressBar, SectionTitle } from '@/components/ui/primitives';
import { EmptyState, ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { barTone, dailyLeftLine, kindVisual, leftLabel, tripDates } from '@/features/trips/present';
import { TripExpenseRow } from '@/features/trips/TripExpenseRow';
import { toISODate } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

/** A trip: what's spent of its own budget, where it went, and every expense by day. */
export default function TripScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const trip = useTrip(id);
  const remove = useDeleteTripExpense();
  const restore = useRestoreTripExpense();
  const toast = useToast();
  const { colors } = useTheme();

  const header = (
    <Stack.Screen
      options={{
        title: trip.data?.name ?? 'Trip',
        headerRight: () => (
          <PressableScale
            scaleTo={0.8}
            hitSlop={12}
            accessibilityRole="button"
            accessibilityLabel="Edit trip"
            onPress={() => router.push(`/trip/${id}/edit`)}>
            <Pencil size={22} color={colors.ink} />
          </PressableScale>
        ),
      }}
    />
  );

  if (trip.isPending) {
    return (
      <>
        {header}
        <View className="flex-1 gap-4 bg-bg p-4">
          <Skeleton height={140} />
          <Skeleton height={64} />
          <Skeleton height={64} />
        </View>
      </>
    );
  }
  if (trip.error) {
    return (
      <>
        {header}
        <ErrorState error={trip.error} onRetry={trip.refetch} />
      </>
    );
  }

  const t = trip.data;
  const today = toISODate(new Date());
  const daily = dailyLeftLine(t, today);
  const days = `${t.days} ${t.days === 1 ? 'day' : 'days'}`;
  // TODO(Trips 7/7): drop the Href casts once the trip expense screen exists (typed routes).
  const addExpense = () => router.push(`/trip/${id}/expense` as Href);
  const openExpense = (e: TripExpense) => router.push(`/trip/${id}/expense?expenseId=${e.id}` as Href);
  const onDelete = (e: TripExpense) =>
    remove.mutate(
      { tripId: id, id: e.id },
      {
        onSuccess: () =>
          toast({
            message: `Deleted ${formatINR(e.amount_paise)}`,
            actionLabel: 'Undo',
            onAction: () =>
              restore.mutate(
                { tripId: id, id: e.id },
                { onError: (err) => toast({ message: errorMessage(err), tone: 'error' }) },
              ),
          }),
        onError: (err) => toast({ message: errorMessage(err), tone: 'error' }),
      },
    );

  return (
    <>
      {header}
      <ScrollView className="flex-1 bg-bg" contentContainerClassName="gap-3 p-4 pb-16">
        <Card className="gap-2">
          <Text className="text-sm text-muted">
            {[tripDates(t.start_date, t.end_date, new Date().getFullYear()), days, t.destination].filter(Boolean).join(' · ')}
          </Text>
          <View className="flex-row items-end justify-between gap-2">
            <Text className="shrink text-xl font-bold text-ink">
              {formatINR(t.spent_paise, { decimals: 0 })} spent
              <Text className="text-base font-normal text-muted"> of {formatINR(t.budget_paise, { decimals: 0 })}</Text>
            </Text>
            <Text className={`text-sm font-semibold ${t.left_paise < 0 ? 'text-danger' : 'text-ink'}`}>
              {leftLabel(t.left_paise)}
            </Text>
          </View>
          <ProgressBar value={t.spent_paise / t.budget_paise} tone={barTone(t)} />
          {daily && <Text className="text-sm text-muted">{daily}</Text>}
          {t.note && <Text className="text-[15px] leading-5 text-ink">{t.note}</Text>}
        </Card>

        <Button title="Add trip expense" onPress={addExpense} />

        {t.by_kind.length > 0 && (
          <View>
            <SectionTitle>Spent on</SectionTitle>
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              className="-mx-4 flex-none"
              contentContainerClassName="gap-2 px-4">
              {t.by_kind.map((k) => (
                <View
                  key={k.kind_id}
                  accessible
                  accessibilityLabel={`${k.name}: ${formatINR(k.total_paise)}`}
                  className="items-center gap-1.5 rounded-2xl border-3 border-outline bg-surface px-3 py-2.5">
                  <Art visual={kindVisual(k)} size={40} />
                  <Text className="text-center text-xs font-bold text-ink" numberOfLines={1}>
                    {k.name}
                  </Text>
                  <Text className="text-sm font-semibold text-ink">{formatINR(k.total_paise, { decimals: 0 })}</Text>
                </View>
              ))}
            </ScrollView>
          </View>
        )}

        {t.sections.length === 0 ? (
          <EmptyState icon={<ReceiptText color={colors.accent} size={26} />} title="No expenses yet" body="Add the first one." />
        ) : (
          t.sections.map((s) => (
            <View key={s.key}>
              <SectionTitle
                action={<Text className="text-xs font-semibold text-muted">{formatINR(s.total_paise, { decimals: 0 })}</Text>}>
                {s.label}
              </SectionTitle>
              <View className="-mx-4">
                {s.expenses.map((e, i) => (
                  <TripExpenseRow
                    key={e.id}
                    expense={e}
                    index={i}
                    showDay={s.day_number == null}
                    onPress={() => openExpense(e)}
                    onDelete={() => onDelete(e)}
                  />
                ))}
              </View>
            </View>
          ))
        )}
      </ScrollView>
    </>
  );
}
