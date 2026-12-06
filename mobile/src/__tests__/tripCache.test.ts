import { QueryClient, QueryObserver } from '@tanstack/react-query';

import { afterTripDeleted, keys } from '@/api/queries';

test('deleting a trip refreshes the list but never refetches the deleted trip', async () => {
  // The trip page and the edit screen still watch the trip while they close. A refetch would
  // 404 and flash "Trip not found" on them before they leave.
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const fetches = { list: 0, trip: 0 };
  const list = new QueryObserver(qc, { queryKey: keys.trips, queryFn: async () => (fetches.list++, []) });
  const trip = new QueryObserver(qc, {
    queryKey: keys.trip('t1'),
    queryFn: async () => {
      if (fetches.trip++ > 0) throw new Error('Trip not found');
      return { id: 't1' };
    },
  });
  const stop = [list.subscribe(() => undefined), trip.subscribe(() => undefined)];
  try {
    await qc.refetchQueries();
    const before = { ...fetches };

    await afterTripDeleted(qc);

    expect(fetches.list).toBe(before.list + 1);
    expect(fetches.trip).toBe(before.trip);
    expect(trip.getCurrentResult().error).toBeNull();
  } finally {
    stop.forEach((s) => s());
    qc.clear();
  }
});
