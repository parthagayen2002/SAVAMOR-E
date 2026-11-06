/** TanStack Query hooks: one place for cache keys and what each mutation invalidates. */
import {
  QueryClient,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';

import { ApiError } from './client';
import { api, type ExpenseFilters } from './endpoints';
import type { ExpenseCreate, ExpensePatch, Occurrence, SimulateIn } from './types';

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
export const useInsights = () =>
  useQuery({ queryKey: [...keys.analytics, 'insights'], queryFn: api.insights.list });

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

/** Purchase simulator: a mutation because each check is a fresh question, not cached data. */
export function useSimulate() {
  return useMutation({ mutationFn: (body: SimulateIn) => api.simulate(body) });
}

/** After onboarding, settings or demo-data changes: refetch everything. */
export function useInvalidateAll() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries();
}
