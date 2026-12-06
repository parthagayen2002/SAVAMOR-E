import { router, type Href } from 'expo-router';
import { Luggage } from 'lucide-react-native';
import { View } from 'react-native';

import { useTrips } from '@/api/queries';
import { Screen } from '@/components/Screen';
import { Button, SectionTitle } from '@/components/ui/primitives';
import { EmptyState, ErrorState, Skeleton } from '@/components/ui/states';
import { groupTrips } from '@/features/trips/present';
import { TripCard } from '@/features/trips/TripCard';
import { toISODate } from '@/lib/dates';
import { useTheme } from '@/theme/ThemeProvider';

/** Trips: each with its own budget, kept apart from the month's spending. */
export default function TripsScreen() {
  const trips = useTrips();
  const { colors } = useTheme();
  // TODO(Trips 6/7): drop the Href casts once the trip screens exist (typed routes).
  const newTrip = () => router.push('/trip/new' as Href);
  const groups = trips.data ? groupTrips(trips.data, toISODate(new Date())) : [];

  return (
    <Screen
      title="Trips"
      right={trips.data && groups.length > 0 ? <Button title="New trip" className="min-h-[44px]" onPress={newTrip} /> : undefined}
      refreshing={trips.isRefetching}
      onRefresh={trips.refetch}>
      {trips.isPending ? (
        <View className="gap-4 pt-2">
          <Skeleton height={110} />
          <Skeleton height={110} />
        </View>
      ) : trips.error ? (
        <ErrorState error={trips.error} onRetry={trips.refetch} />
      ) : groups.length === 0 ? (
        <EmptyState
          icon={<Luggage color={colors.accent} size={26} />}
          title="Plan your first trip"
          body="A trip has its own budget. What you spend on it stays out of your month."
          action={{ label: 'New trip', onPress: newTrip }}
        />
      ) : (
        groups.map((group) => (
          <View key={group.title}>
            <SectionTitle>{group.title}</SectionTitle>
            <View className="gap-3">
              {group.trips.map((trip, i) => (
                <TripCard key={trip.id} trip={trip} index={i} onPress={() => router.push(`/trip/${trip.id}` as Href)} />
              ))}
            </View>
          </View>
        ))
      )}
    </Screen>
  );
}
