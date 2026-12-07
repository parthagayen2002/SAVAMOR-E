import { http, request } from './client';
import type {
  AuthResponse,
  AuthWithKey,
  ConfirmResult,
  Draft,
  ImportBatch,
  ImportBatchSummary,
  ImportRowPatch,
  BudgetPlan,
  BudgetPlanIn,
  Category,
  CategoryTotals,
  Compare,
  DemoProfile,
  Expense,
  ExpenseCreate,
  ExpenseKind,
  ExpensePage,
  ExpensePatch,
  Forecast,
  Home,
  Income,
  IncomeCreate,
  Insights,
  Leaderboard,
  NameCount,
  Occurrence,
  RecurringBill,
  RecurringCreate,
  SavingsGoal,
  SavingsGoalCreate,
  SavingsGoalPatch,
  SeedResult,
  SimulateIn,
  Simulation,
  Commitments,
  DeviceIn,
  MorningSummary,
  HourHeatmap,
  SpendCalendar,
  Trip,
  TripCreate,
  TripDetail,
  TripExpense,
  TripExpenseCreate,
  TripExpensePatch,
  TripKind,
  TripKindCreate,
  TripPatch,
  SavingsEntry,
  SavingsEntryIn,
  SavingsOverview,
  SavingsPlan,
  SavingsPlanCreate,
  SavingsPlanPatch,
  Upcoming,
  Wishlist,
  WishlistCreate,
  WishlistItem,
  RecoveryKey,
  TokenPair,
  User,
} from './types';

export type ExpenseFilters = {
  q?: string;
  category_id?: string[];
  kind?: ExpenseKind;
  from?: string;
  to?: string;
};

export const api = {
  auth: {
    login: (email: string, password: string) =>
      request<AuthResponse>('POST', '/auth/login', { body: { email, password }, auth: false }),
    register: (email: string, password: string, display_name?: string) =>
      request<AuthWithKey>('POST', '/auth/register', {
        body: { email, password, display_name: display_name || null, timezone: 'Asia/Kolkata' },
        auth: false,
      }),
    recover: (email: string, recovery_key: string, new_password: string) =>
      request<AuthWithKey>('POST', '/auth/recover', { body: { email, recovery_key, new_password }, auth: false }),
    logout: (refresh_token: string) =>
      request<void>('POST', '/auth/logout', { body: { refresh_token }, auth: false }),
  },
  me: {
    get: () => http.get<User>('/me'),
    update: (patch: Partial<Pick<User, 'display_name' | 'timezone' | 'cycle_start_day'>>) =>
      http.patch<User>('/me', patch),
    changePassword: (current_password: string, new_password: string) =>
      http.post<TokenPair>('/me/password', { current_password, new_password }),
    newRecoveryKey: (password: string) => http.post<RecoveryKey>('/me/recovery-key', { password }),
    delete: (password: string) => http.post<void>('/me/delete', { password }),
  },
  dashboard: () => http.get<Home>('/dashboard'),
  categories: () => http.get<Category[]>('/categories'),
  expenses: {
    list: (filters: ExpenseFilters, cursor?: string | null, limit = 50) =>
      http.get<ExpensePage>('/expenses', { ...filters, cursor: cursor ?? undefined, limit }),
    get: (id: string) => http.get<Expense>(`/expenses/${id}`),
    create: (body: ExpenseCreate) => http.post<Expense>('/expenses', body),
    bulk: (items: ExpenseCreate[], source: 'manual' | 'nl' = 'manual') =>
      http.post<Expense[]>('/expenses/bulk', { items, source }),
    update: (id: string, patch: ExpensePatch) => http.patch<Expense>(`/expenses/${id}`, patch),
    remove: (id: string) => http.delete(`/expenses/${id}`),
    restore: (id: string) => http.post<Expense>(`/expenses/${id}/restore`),
    merchants: (q: string) => http.get<NameCount[]>('/merchants', { q, limit: 6 }),
  },
  budget: {
    current: () => http.get<BudgetPlan | null>('/budget-plans/current'),
    save: (body: BudgetPlanIn) => http.put<BudgetPlan>('/budget-plans', body),
  },
  goals: {
    list: () => http.get<SavingsGoal[]>('/savings-goals'),
    create: (body: SavingsGoalCreate) => http.post<SavingsGoal>('/savings-goals', body),
    update: (id: string, patch: SavingsGoalPatch) => http.patch<SavingsGoal>(`/savings-goals/${id}`, patch),
    remove: (id: string) => http.delete(`/savings-goals/${id}`),
  },
  bills: {
    list: () => http.get<RecurringBill[]>('/recurring-expenses'),
    create: (body: RecurringCreate) => http.post<RecurringBill>('/recurring-expenses', body),
    remove: (id: string) => http.delete(`/recurring-expenses/${id}`),
    markPaid: (bill: Pick<Occurrence, 'recurring_expense_id' | 'due_date'>) =>
      http.post<Expense>(`/recurring-expenses/${bill.recurring_expense_id}/mark-paid`, {
        occurrence_date: bill.due_date,
      }),
  },
  income: {
    list: () => http.get<Income[]>('/income-sources'),
    create: (body: IncomeCreate) => http.post<Income>('/income-sources', body),
  },
  analytics: {
    compare: () => http.get<Compare>('/analytics/compare'),
    categories: (cycleOffset = 0) =>
      http.get<CategoryTotals>('/analytics/categories', { cycle_offset: cycleOffset }),
    heatmap: (weeks = 8) => http.get<HourHeatmap>('/analytics/heatmap', { weeks }),
    calendar: (cycleOffset = 0) => http.get<SpendCalendar>('/analytics/calendar', { cycle_offset: cycleOffset }),
  },
  forecast: {
    current: () => http.get<Forecast>('/forecast/current'),
    leaderboard: () => http.get<Leaderboard>('/forecast/leaderboard'),
  },
  insights: {
    list: (friendly = false) => http.get<Insights>('/insights', friendly ? { wording: 'friendly' } : {}),
    dismiss: (id: string) => http.post<void>(`/insights/${id}/dismiss`),
    restore: () => http.delete<{ restored: number }>('/insights/dismissals'),
  },
  /** Typed shorthand → drafts (nothing saved); save confirmed ones with expenses.bulk. */
  parseNatural: (text: string) => http.post<{ drafts: Draft[]; note: string }>('/parse/natural', { text }),
  imports: {
    list: () => http.get<ImportBatchSummary[]>('/imports'),
    get: (id: string) => http.get<ImportBatch>(`/imports/${id}`),
    sms: (text: string) => http.post<ImportBatch>('/imports/sms', { text }),
    csv: (filename: string | null, content: string) => http.post<ImportBatch>('/imports/csv', { filename, content }),
    patchRow: (id: string, rowId: string, patch: ImportRowPatch) =>
      http.patch<ImportBatch>(`/imports/${id}/rows/${rowId}`, patch),
    confirm: (id: string) => http.post<ConfirmResult>(`/imports/${id}/confirm`),
    discard: (id: string) => http.delete(`/imports/${id}`),
  },
  wishlist: {
    list: () => http.get<Wishlist>('/wishlist'),
    add: (body: WishlistCreate) => http.post<WishlistItem>('/wishlist', body),
    buy: (id: string) => http.post<WishlistItem>(`/wishlist/${id}/buy`, {}),
    drop: (id: string) => http.post<WishlistItem>(`/wishlist/${id}/drop`),
    wait: (id: string) => http.post<WishlistItem>(`/wishlist/${id}/wait`),
    remove: (id: string) => http.delete(`/wishlist/${id}`),
  },
  /** Trip plan: trips with their own budget. Separate from the monthly money. */
  trips: {
    list: () => http.get<Trip[]>('/trips'),
    get: (id: string) => http.get<TripDetail>(`/trips/${id}`),
    create: (body: TripCreate) => http.post<Trip>('/trips', body),
    update: (id: string, body: TripPatch) => http.patch<Trip>(`/trips/${id}`, body),
    remove: (id: string) => http.delete(`/trips/${id}`),
    addExpense: (tripId: string, body: TripExpenseCreate) => http.post<TripExpense>(`/trips/${tripId}/expenses`, body),
    updateExpense: (tripId: string, id: string, body: TripExpensePatch) =>
      http.patch<TripExpense>(`/trips/${tripId}/expenses/${id}`, body),
    removeExpense: (tripId: string, id: string) => http.delete(`/trips/${tripId}/expenses/${id}`),
    restoreExpense: (tripId: string, id: string) => http.post<TripExpense>(`/trips/${tripId}/expenses/${id}/restore`),
    kinds: () => http.get<TripKind[]>('/trip-kinds'),
    addKind: (body: TripKindCreate) => http.post<TripKind>('/trip-kinds', body),
    removeKind: (id: string) => http.delete(`/trip-kinds/${id}`),
  },
  /** What the morning notification says for today or tomorrow (scheduled on the phone). */
  morning: (day: 'today' | 'tomorrow', friendly = false) =>
    http.get<MorningSummary>('/summary/morning', friendly ? { day, wording: 'friendly' } : { day }),
  features: () => http.get<{ ai_rephrase: boolean }>('/features'),
  devices: {
    register: (body: DeviceIn) => http.post('/devices', body),
    unregister: (token: string) => http.delete(`/devices/${encodeURIComponent(token)}`),
  },
  /** EMIs and insurance (bills with bill_type emi / insurance) at a glance. */
  commitments: () => http.get<Commitments>('/commitments'),
  savings: {
    list: () => http.get<SavingsOverview>('/savings-plans'),
    create: (body: SavingsPlanCreate) => http.post<SavingsPlan>('/savings-plans', body),
    update: (id: string, patch: SavingsPlanPatch) => http.patch<SavingsPlan>(`/savings-plans/${id}`, patch),
    remove: (id: string) => http.delete(`/savings-plans/${id}`),
    addEntry: (id: string, body: SavingsEntryIn) => http.post<SavingsEntry>(`/savings-plans/${id}/entries`, body),
    removeEntry: (id: string, entryId: string) => http.delete(`/savings-plans/${id}/entries/${entryId}`),
  },
  /** Bill due dates from the start of this cycle through `through` (YYYY-MM-DD). */
  upcomingBills: (through: string) => http.get<Upcoming>('/recurring-expenses/upcoming', { through }),
  /** "Can I afford it?" Read-only: nothing is saved. */
  simulate: (body: SimulateIn) => http.post<Simulation>('/simulate/purchase', body),
  demo: {
    profiles: () => http.get<DemoProfile[]>('/demo/profiles'),
    /** `budgetPaise` replaces the profile's own monthly budget; its category limits are resized to fit. */
    seed: (profile: string, months = 4, budgetPaise?: number) =>
      http.post<SeedResult>('/demo/seed', { profile, months, budget_paise: budgetPaise }),
    wipe: () => http.delete<Record<string, number>>('/demo/data'),
  },
};
