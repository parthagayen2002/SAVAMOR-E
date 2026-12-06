import { Stack, useLocalSearchParams } from 'expo-router';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { useTrip } from '@/api/queries';
import { EmptyState, ErrorState, Skeleton } from '@/components/ui/states';
import { TripExpenseEditor } from '@/features/trips/TripExpenseEditor';

/** Add a trip expense, or edit one with `?expenseId=`. */
export default function TripExpenseScreen() {
  const { id, expenseId } = useLocalSearchParams<{ id: string; expenseId?: string }>();
  const trip = useTrip(id);
  const title = <Stack.Screen options={{ title: expenseId ? 'Edit trip expense' : 'Add trip expense' }} />;

  if (expenseId && trip.isPending) {
    return (
      <View className="flex-1 gap-4 bg-bg p-4">
        {title}
        <Skeleton height={72} />
        <Skeleton height={88} />
        <Skeleton height={44} />
      </View>
    );
  }
  if (expenseId && trip.error) return <ErrorState error={trip.error} onRetry={trip.refetch} />;
  const expense = expenseId ? trip.data?.sections.flatMap((s) => s.expenses).find((e) => e.id === expenseId) : undefined;

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      {title}
      <ScrollView contentContainerClassName="p-4 pb-12" keyboardShouldPersistTaps="handled">
        {expenseId && !expense ? (
          <EmptyState title="This expense is gone" body="It may have been deleted." />
        ) : (
          <TripExpenseEditor key={expense?.id ?? 'new'} tripId={id} initial={expense} />
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
