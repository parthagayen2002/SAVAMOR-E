/** Friendly aliases over the generated OpenAPI types (regenerate with `npm run gen:api`). */
import type { components } from './schema';

type S = components['schemas'];

export type User = S['UserOut'];
export type AuthResponse = S['AuthOut'];
export type TokenPair = S['TokenPair'];
export type Category = S['CategoryOut'];
export type Expense = S['ExpenseOut'];
export type ExpensePage = S['ExpensePage'];
export type ExpenseCreate = S['ExpenseCreate'];
export type ExpensePatch = S['ExpensePatch'];
export type ExpenseKind = Expense['kind'];
export type RecurringBill = S['RecurringOut'];
export type RecurringCreate = S['RecurringCreate'];
export type Occurrence = S['OccurrenceOut'];
export type Income = S['IncomeOut'];
export type IncomeCreate = S['IncomeCreate'];
export type BudgetPlan = S['BudgetPlanOut'];
export type BudgetPlanIn = S['BudgetPlanIn'];
export type CategoryLimit = S['CategoryLimit'];
export type SavingsGoal = S['SavingsGoalOut'];
export type SavingsGoalCreate = S['SavingsGoalCreate'];
export type SavingsGoalPatch = S['SavingsGoalPatch'];
export type Home = S['HomeSummary'];
export type SafeToSpend = S['SafeToSpendOut'];
export type Runway = S['RunwayOut'];
export type CategorySpend = S['CategorySpend'];
export type Compare = S['CompareOut'];
export type CategoryTotals = S['CategoryTotalsOut'];
export type ApiWarning = S['Warning'];
export type DemoProfile = S['ProfileOut'];
export type SeedResult = S['SeedOut'];
export type NameCount = S['NameCount'];
export type Forecast = S['ForecastOut'];
export type Leaderboard = S['LeaderboardOut'];
export type SimulateIn = S['SimulateIn'];
export type Simulation = S['SimulationOut'];
