import { router, useLocalSearchParams } from 'expo-router';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { useDeleteTrip, useTrip } from '@/api/queries';
import { Button } from '@/components/ui/primitives';
import { ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { confirmDestructive } from '@/features/trips/confirm';
import { deleteTripQuestion } from '@/features/trips/present';
import { TripForm } from '@/features/trips/TripForm';

export default function EditTripScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const trip = useTrip(id);
  const remove = useDeleteTrip();
  const toast = useToast();

  if (trip.isPending) {
    return (
      <View className="flex-1 gap-4 bg-bg p-4">
        <Skeleton height={72} />
        <Skeleton height={44} />
        <Skeleton height={44} />
      </View>
    );
  }
  if (trip.error) return <ErrorState error={trip.error} onRetry={trip.refetch} />;
  const t = trip.data;

  const askDelete = () =>
    confirmDestructive(deleteTripQuestion(t), "This can't be undone.", 'Delete', () =>
      remove.mutate(t.id, {
        onSuccess: () => {
          router.dismissTo('/trips');
          toast({ message: `Deleted “${t.name}”` });
        },
        onError: (err) => toast({ message: errorMessage(err), tone: 'error' }),
      }),
    );

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-12" keyboardShouldPersistTaps="handled">
        <TripForm
          initial={t}
          onSaved={() => {
            toast({ message: 'Saved', tone: 'success' });
            router.back();
          }}
        />
        <Button title="Delete trip" variant="danger" className="mt-3" disabled={remove.isPending} onPress={askDelete} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
