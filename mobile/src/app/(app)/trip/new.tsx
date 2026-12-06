import { router } from 'expo-router';
import { KeyboardAvoidingView, Platform, ScrollView } from 'react-native';

import { useToast } from '@/components/ui/Toast';
import { TripForm } from '@/features/trips/TripForm';

export default function NewTripScreen() {
  const toast = useToast();
  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-12" keyboardShouldPersistTaps="handled">
        <TripForm
          onSaved={(trip) => {
            toast({ message: `Saved ${trip.name}`, tone: 'success' });
            router.replace(`/trip/${trip.id}`);
          }}
        />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
