/** TanStack Query hooks: one place for cache keys and what each mutation invalidates. */
import {
  QueryClient,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';

import { useAiWording } from '@/lib/localFlag';

import { ApiError } from './client';
import { api, type ExpenseFilters } from './endpoints';
import type {
  ExpenseCreate,
  ExpensePatch,
  ImportBatch,
  ImportRowPatch,
  Occurrence,
  RecurringCreate,
  SimulateIn,
  TripCreate,
  TripExpenseCreate,
  TripExpensePatch,
  TripKindCreate,
  TripPatch,
  WishlistCreate,
} from './types';

export const keys = {
  dashboard: ['dashboard'] as const,
  expenses: ['expenses'] as const,
  expenseList: (f: ExpenseFilters) => ['expenses', 'list', f] as const,
  expense: (id: string) => ['expenses', 'one', id] as const,
  categories: ['categories'] as const,
  budget: ['budget'] as const,
  goals: ['goals'] as const,
  bills: ['bills'] as const,
  analytics: ['analytics'] as const,
  me: ['me'] as const,
  imports: ['imports'] as const,
  wishlist: ['wishlist'] as const,
  commitments: ['bills', 'commitments'] as const,
  savings: ['savings'] as const,
  reminderBills: ['bills', 'reminders'] as const,
  trips: ['trips'] as const,
  trip: (id: string) => ['trips', id] as const,
  tripKinds: ['trip-kinds'] as const,
};

export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry: (count, error) =>
          count < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
      },
    },
  });
}

/** Anything that changes money totals refreshes these. */
function useInvalidateMoney() {
  const qc = useQueryClient();
  return () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: keys.dashboard }),
      qc.invalidateQueries({ queryKey: keys.expenses }),
      qc.invalidateQueries({ queryKey: keys.analytics }),
    ]);
}

export const useDashboard = () => useQuery({ queryKey: keys.dashboard, queryFn: api.dashboard });

export const useCategories = () =>
  useQuery({ queryKey: keys.categories, queryFn: api.categories, staleTime: 5 * 60_000 });

export const useBudget = () => useQuery({ queryKey: keys.budget, queryFn: api.budget.current });
export const useGoals = () => useQuery({ queryKey: keys.goals, queryFn: api.goals.list });
export const useBills = () => useQuery({ queryKey: keys.bills, queryFn: api.bills.list });
export const useMe = () => useQuery({ queryKey: keys.me, queryFn: api.me.get });
export const useCompare = () =>
  useQuery({ queryKey: [...keys.analytics, 'compare'], queryFn: api.analytics.compare });
export const useCategoryTotals = () =>
  useQuery({ queryKey: [...keys.analytics, 'categories'], queryFn: () => api.analytics.categories() });

export function useExpense(id: string) {
  return useQuery({ queryKey: keys.expense(id), queryFn: () => api.expenses.get(id) });
}

export function useExpenseList(filters: ExpenseFilters) {
  return useInfiniteQuery({
    queryKey: keys.expenseList(filters),
    queryFn: ({ pageParam }) => api.expenses.list(filters, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
  });
}

export function useCreateExpense() {
  const invalidate = useInvalidateMoney();
  return useMutation({
    mutationFn: (body: ExpenseCreate) => api.expenses.create(body),
    onSuccess: invalidate,
  });
}

export function useUpdateExpense(id: string) {
  const invalidate = useInvalidateMoney();
  return useMutation({
    mutationFn: (patch: ExpensePatch) => api.expenses.update(id, patch),
    onSuccess: invalidate,
  });
}

export function useDeleteExpense() {
  const invalidate = useInvalidateMoney();
  return useMutation({ mutationFn: (id: string) => api.expenses.remove(id), onSuccess: invalidate });
}

export function useRestoreExpense() {
  const invalidate = useInvalidateMoney();
  return useMutation({ mutationFn: (id: string) => api.expenses.restore(id), onSuccess: invalidate });
}

export function useMarkPaid() {
  const qc = useQueryClient();
  const invalidate = useInvalidateMoney();
  return useMutation({
    mutationFn: (bill: Occurrence) => api.bills.markPaid(bill),
    onSuccess: () => Promise.all([invalidate(), qc.invalidateQueries({ queryKey: keys.bills })]),
  });
}

// Forecast and insights live under the analytics key, so any money change refreshes them too.
export const useForecast = () =>
  useQuery({ queryKey: [...keys.analytics, 'forecast'], queryFn: api.forecast.current });
export const useLeaderboard = () =>
  useQuery({ queryKey: [...keys.analytics, 'leaderboard'], queryFn: api.forecast.leaderboard });
export function useInsights() {
  const [friendly] = useAiWording();
  return useQuery({ queryKey: [...keys.analytics, 'insights', friendly], queryFn: () => api.insights.list(friendly) });
}

/** Optional server features (AI rewording). Rarely changes. */
export const useFeatures = () => useQuery({ queryKey: ['features'], queryFn: api.features, staleTime: 10 * 60_000 });

export function useDismissInsight() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.insights.dismiss(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...keys.analytics, 'insights'] }),
  });
}

export function useRestoreInsights() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.insights.restore(),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...keys.analytics, 'insights'] }),
  });
}

// ---------- typed shorthand and imports (Phase 5A) ----------

export const useParseNatural = () => useMutation({ mutationFn: (text: string) => api.parseNatural(text) });

export function useBulkCreate() {
  const invalidate = useInvalidateMoney();
  return useMutation({
    mutationFn: (items: ExpenseCreate[]) => api.expenses.bulk(items, 'nl'),
    onSuccess: invalidate,
  });
}

export const useImports = () => useQuery({ queryKey: keys.imports, queryFn: api.imports.list });
export const useImport = (id: string) =>
  useQuery({ queryKey: [...keys.imports, id], queryFn: () => api.imports.get(id) });

/** Starting an import puts the parsed batch straight into the cache for the review screen. */
export function useStartImport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: { sms: string } | { bill: string } | { filename: string | null; content: string }) =>
      'sms' in input
        ? api.imports.sms(input.sms)
        : 'bill' in input
          ? api.imports.bill(input.bill)
          : api.imports.csv(input.filename, input.content),
    onSuccess: (batch: ImportBatch) => {
      qc.setQueryData([...keys.imports, batch.id], batch);
      qc.invalidateQueries({ queryKey: keys.imports, exact: true });
    },
  });
}

export function usePatchImportRow(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ rowId, patch }: { rowId: string; patch: ImportRowPatch }) => api.imports.patchRow(id, rowId, patch),
    onSuccess: (batch) => qc.setQueryData([...keys.imports, id], batch),
  });
}

export function useConfirmImport(id: string) {
  const qc = useQueryClient();
  const invalidate = useInvalidateMoney();
  return useMutation({
    mutationFn: () => api.imports.confirm(id),
    onSuccess: (result) => {
      qc.setQueryData([...keys.imports, id], result.batch);
      qc.invalidateQueries({ queryKey: keys.imports, exact: true });
      return invalidate();
    },
  });
}

/** Purchase simulator: a mutation because each check is a fresh question, not cached data. */
export function useSimulate() {
  return useMutation({ mutationFn: (body: SimulateIn) => api.simulate(body) });
}

// ---------- heatmap (Phase 5C) ----------

/** Under 'analytics', so any new or edited expense refreshes them. */
export const useHourHeatmap = (weeks: number) =>
  useQuery({ queryKey: [...keys.analytics, 'heatmap', weeks], queryFn: () => api.analytics.heatmap(weeks) });
export const useSpendCalendar = (cycleOffset: number) =>
  useQuery({ queryKey: [...keys.analytics, 'calendar', cycleOffset], queryFn: () => api.analytics.calendar(cycleOffset) });

// ---------- wishlist (Phase 5B) ----------

export const useWishlist = () => useQuery({ queryKey: keys.wishlist, queryFn: api.wishlist.list });
/** The same data, only fetched when `enabled` (the reminder sync). */
export const useWishlistQuery = (enabled: boolean) =>
  useQuery({ queryKey: keys.wishlist, queryFn: api.wishlist.list, enabled });

export function useAddToWishlist() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: WishlistCreate) => api.wishlist.add(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.wishlist }),
  });
}

/** buy | drop | wait | remove. Buying records an expense, so money totals refresh too. */
export function useWishlistAction() {
  const qc = useQueryClient();
  const invalidateMoney = useInvalidateMoney();
  return useMutation({
    mutationFn: async ({ id, action }: { id: string; action: 'buy' | 'drop' | 'wait' | 'remove' }) => {
      await api.wishlist[action](id);
    },
    onSuccess: (_data, { action }) =>
      Promise.all([qc.invalidateQueries({ queryKey: keys.wishlist }), action === 'buy' ? invalidateMoney() : null]),
  });
}

/** Under 'dashboard', so any money change refreshes the scheduled morning summary. */
export function useMorningSummary(day: 'today' | 'tomorrow', enabled: boolean) {
  const [friendly] = useAiWording();
  return useQuery({
    queryKey: [...keys.dashboard, 'morning', day, friendly],
    queryFn: () => api.morning(day, friendly),
    enabled,
  });
}

/** Unpaid bill due dates for the reminder schedule (through `through`). */
export const useReminderBills = (through: string, enabled: boolean) =>
  useQuery({ queryKey: [...keys.reminderBills, through], queryFn: () => api.upcomingBills(through), enabled });

// ---------- EMIs, insurance and savings (Phase 5E) ----------

/** Under the 'bills' key, so adding or paying a bill refreshes it too. */
export const useCommitments = () => useQuery({ queryKey: keys.commitments, queryFn: api.commitments });
export const useSavings = () => useQuery({ queryKey: keys.savings, queryFn: api.savings.list });

/** Any savings change: the plans, and the dashboard (contributions feed the income check). */
export function useSavingsMutation<T>(fn: (input: T) => Promise<unknown>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () =>
      Promise.all([qc.invalidateQueries({ queryKey: keys.savings }), qc.invalidateQueries({ queryKey: keys.dashboard })]),
  });
}

/** Add an EMI / insurance policy (a bill with details): bills, commitments and Home refresh. */
export function useCreateCommitment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: RecurringCreate) => api.bills.create(body),
    onSuccess: () =>
      Promise.all([qc.invalidateQueries({ queryKey: keys.bills }), qc.invalidateQueries({ queryKey: keys.dashboard })]),
  });
}

export function useRemoveBill() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.bills.remove(id),
    onSuccess: () =>
      Promise.all([qc.invalidateQueries({ queryKey: keys.bills }), qc.invalidateQueries({ queryKey: keys.dashboard })]),
  });
}

/** After onboarding or settings changes: refetch everything. */
export function useInvalidateAll() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries();
}

// ---------- trip plan ----------
// Trip money is separate from the month: these never refresh the money queries.

export const useTrips = () => useQuery({ queryKey: keys.trips, queryFn: api.trips.list });
export const useTrip = (id: string) => useQuery({ queryKey: keys.trip(id), queryFn: () => api.trips.get(id) });
export const useTripKinds = () => useQuery({ queryKey: keys.tripKinds, queryFn: api.trips.kinds });

/** Create (no id) or edit a trip. */
export function useSaveTrip() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: TripCreate | TripPatch }) =>
      id ? api.trips.update(id, body) : api.trips.create(body as TripCreate),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.trips }),
  });
}

/** After a trip is deleted, refresh the list only. The trip page and the edit screen still
 *  watch the trip while they close: refetching it would 404 and flash "Trip not found". */
export const afterTripDeleted = (qc: QueryClient) =>
  qc.invalidateQueries({ queryKey: keys.trips, exact: true });

export function useDeleteTrip() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.trips.remove(id),
    onSuccess: () => afterTripDeleted(qc),
  });
}

/** Add (no id) or edit a trip expense. */
export function useSaveTripExpense() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ tripId, id, body }: { tripId: string; id?: string; body: TripExpenseCreate | TripExpensePatch }) =>
      id ? api.trips.updateExpense(tripId, id, body) : api.trips.addExpense(tripId, body as TripExpenseCreate),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.trips }),
  });
}

export function useDeleteTripExpense() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ tripId, id }: { tripId: string; id: string }) => api.trips.removeExpense(tripId, id),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.trips }),
  });
}

export function useRestoreTripExpense() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ tripId, id }: { tripId: string; id: string }) => api.trips.restoreExpense(tripId, id),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.trips }),
  });
}

export function useAddTripKind() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: TripKindCreate) => api.trips.addKind(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.tripKinds }),
  });
}

/** Its expenses move to Other, so trips refresh too. */
export function useDeleteTripKind() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.trips.removeKind(id),
    onSuccess: () =>
      Promise.all([qc.invalidateQueries({ queryKey: keys.tripKinds }), qc.invalidateQueries({ queryKey: keys.trips })]),
  });
}
