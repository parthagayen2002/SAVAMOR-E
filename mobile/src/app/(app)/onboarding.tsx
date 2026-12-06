import { router } from 'expo-router';
import { Trash2 } from 'lucide-react-native';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api } from '@/api/endpoints';
import { useCategories, useInvalidateAll } from '@/api/queries';
import { BrandHeader, DeveloperCredit } from '@/components/brand';
import { DayPicker } from '@/components/DayPicker';
import { Button, Card, Chip, Segmented, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { amountForPeriod, cycleDays, ordinal } from '@/lib/dates';
import { formatINR, parseRupees } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';
import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { APP_NAME } from '@/constants/brand';

const PRESETS = [
  { name: 'Rent', amount: '', day: 5 },
  { name: 'Hostel / PG fee', amount: '', day: 5 },
  { name: 'Mobile recharge', amount: '299', day: 10 },
  { name: 'WiFi', amount: '799', day: 8 },
  { name: 'Netflix', amount: '649', day: 20 },
  { name: 'Spotify', amount: '119', day: 15 },
];

type Bill = { name: string; paise: number; day: number };
const STEPS = ['Budget', 'Cycle', 'Income', 'Bills'] as const;

type Period = 'month' | 'day';
const PERIODS: { value: Period; label: string }[] = [
  { value: 'month', label: 'Per month' },
  { value: 'day', label: 'Per day' },
];

export default function OnboardingScreen() {
  const toast = useToast();
  const invalidateAll = useInvalidateAll();
  const { colors } = useTheme();
  const categories = useCategories();
  const [welcome, setWelcome] = useState(true);
  const [step, setStep] = useState(0);
  const [budget, setBudget] = useState('');
  // What was last typed, and for which period: the switch restates from this.
  const [typedFor, setTypedFor] = useState<{ period: Period; amount: string }>({ period: 'month', amount: '' });
  const [period, setPeriod] = useState<Period>('month');
  const [cycleDay, setCycleDay] = useState(1);
  const [income, setIncome] = useState('');
  const [payDay, setPayDay] = useState<number | null>(null);
  const [bills, setBills] = useState<Bill[]>([]);
  const [draft, setDraft] = useState({ name: '', amount: '', day: 5 });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [seeding, setSeeding] = useState<string | null>(null);

  // The server keeps one budget per month (cycle): a per-day amount is saved as that amount
  // × the days in the current cycle.
  const days = cycleDays(cycleDay);
  const typed = parseRupees(budget);
  const monthlyBudget = typed ? (period === 'day' ? typed * days : typed) : null;
  // Shown under the amount, and again on the cycle step, since the start day changes the count.
  const perDayTotal =
    period === 'day' && monthlyBudget !== null ? `That's ${formatINR(monthlyBudget, { decimals: 0 })} for this month (${days} days)` : null;
  // Flipping the switch restates what was typed, and flipping back gives it back exactly, as on the
  // budget screen.
  const switchPeriod = (next: Period) => {
    if (next === period) return;
    setBudget(amountForPeriod(typedFor, next, days));
    setPeriod(next);
  };

  const next = () => {
    setError(null);
    if (step === 0 && monthlyBudget === null) return setError('Enter your spending budget');
    if (step === 2 && income && parseRupees(income) === null) return setError('Enter a valid amount, or skip');
    setStep((s) => s + 1);
  };

  const addBill = () => {
    const paise = parseRupees(draft.amount);
    if (!draft.name.trim() || paise === null) return setError('Give the bill a name and an amount');
    setBills((b) => [...b, { name: draft.name.trim(), paise, day: draft.day }]);
    setDraft({ name: '', amount: '', day: 5 });
    setError(null);
  };

  const finish = async () => {
    setSaving(true);
    setError(null);
    try {
      // Cycle day first: the budget's start date depends on it.
      await api.me.update({ cycle_start_day: cycleDay });
      await api.budget.save({ budget_paise: monthlyBudget!, category_limits: [] });
      const incomePaise = income ? parseRupees(income) : null;
      if (incomePaise) {
        await api.income.create({
          name: 'Income',
          amount_paise: incomePaise,
          frequency: 'monthly',
          pay_day: payDay ?? cycleDay,
        });
      }
      const billsCategory = categories.data?.find((c) => c.name === 'Bills & subscriptions');
      if (bills.length && !billsCategory) throw new Error('Categories are still loading; try again');
      for (const b of bills) {
        await api.bills.create({ name: b.name, amount_paise: b.paise, category_id: billsCategory!.id, due_day: b.day });
      }
      await invalidateAll();
      toast({ message: "You're all set", tone: 'success' });
      router.replace('/');
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const loadDemo = async (profile: 'student' | 'young_professional') => {
    // The demo uses the budget typed above, never one of its own.
    if (monthlyBudget === null) return setError('Type your budget above first, then pick a demo');
    setError(null);
    setSeeding(profile);
    try {
      // Same cycle start as the total shown under the amount, so the saved budget matches it.
      await api.me.update({ cycle_start_day: cycleDay });
      await api.demo.seed(profile, 4, monthlyBudget);
      await invalidateAll();
      toast({ message: 'Demo data loaded. Remove it anytime in Settings.', tone: 'success' });
      router.replace('/');
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSeeding(null);
    }
  };

  if (welcome) {
    return (
      <SafeAreaView className="flex-1 bg-bg">
        <ScrollView contentContainerClassName="flex-grow justify-center px-6 pb-6 pt-10">
          <BrandHeader logoSize={96} wordmarkSize={44} />
          <Card className="mt-10">
            <Text className="text-lg font-bold text-ink">Welcome! 👋</Text>
            <Text className="mt-2 text-[15px] leading-6 text-muted">
              Tell {APP_NAME} your spending budget (per month or per day), when your month starts, and any regular bills. It then
              works out a safe amount to spend each day, and shows you why.
            </Text>
            <Text className="mt-2 text-[15px] leading-6 text-muted">Takes about a minute. You can change it all later.</Text>
          </Card>
          <Button title="Let's set up" className="mt-6" onPress={() => setWelcome(false)} />
          <DeveloperCredit />
        </ScrollView>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView className="flex-1 bg-bg">
      <KeyboardAvoidingView className="flex-1" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <View className="flex-row gap-2 px-6 pt-4" accessibilityLabel={`Step ${step + 1} of ${STEPS.length}`}>
          {STEPS.map((s, i) => (
            <View key={s} className={`h-3 flex-1 rounded-full border-2 border-outline ${i <= step ? 'bg-mint' : 'bg-raised'}`} />
          ))}
        </View>
        <ScrollView contentContainerClassName="px-6 pb-10 pt-6" keyboardShouldPersistTaps="handled">
          {step === 0 && (
            <>
              <Title text="How much do you plan to spend?" sub="This is your spending budget. Savings goals are set separately." />
              <View className="mb-4">
                <Segmented<Period> value={period} onChange={switchPeriod} options={PERIODS} />
              </View>
              <TextField
                big
                prefix="₹"
                value={budget}
                onChangeText={(v) => {
                  setBudget(v);
                  setTypedFor({ period, amount: v });
                  setError(null);
                }}
                placeholder={period === 'day' ? '1,000' : '30,000'}
                keyboardType="decimal-pad"
                autoFocus
                accessibilityLabel={period === 'day' ? 'Spending budget per day, in rupees' : 'Spending budget per month, in rupees'}
                hint={perDayTotal ?? undefined}
              />
              <Card className="mt-6">
                <Text className="text-base font-semibold text-ink">Just exploring?</Text>
                <Text className="mt-1 text-sm leading-5 text-muted">
                  Load a few months of realistic demo data with the budget above. It&apos;s clearly marked and you can remove
                  it later.
                </Text>
                <View className="mt-3 flex-row gap-2">
                  <Button title="Student" variant="secondary" className="flex-1" loading={seeding === 'student'} disabled={!!seeding} onPress={() => loadDemo('student')} />
                  <Button title="Professional" variant="secondary" className="flex-1" loading={seeding === 'young_professional'} disabled={!!seeding} onPress={() => loadDemo('young_professional')} />
                </View>
              </Card>
            </>
          )}

          {step === 1 && (
            <>
              <Title text="When does your month start?" sub="Usually the day your pocket money or salary arrives." />
              <DayPicker label="Cycle starts on the" value={cycleDay} onChange={setCycleDay} />
              {perDayTotal && <Text className="text-sm leading-5 text-muted">{perDayTotal}</Text>}
            </>
          )}

          {step === 2 && (
            <>
              <Title text="Monthly income (optional)" sub="Used to warn you if your budget leaves too little for savings." />
              <TextField big prefix="₹" value={income} onChangeText={setIncome} placeholder="0" keyboardType="decimal-pad" />
              {!!income && <DayPicker label="Arrives on the" value={payDay ?? cycleDay} onChange={setPayDay} />}
            </>
          )}

          {step === 3 && (
            <>
              <Title text="Regular bills (optional)" sub={`Rent, hostel fee, subscriptions. ${APP_NAME} keeps this money aside before telling you what's safe to spend.`} />
              <View className="mb-3 flex-row flex-wrap gap-2">
                {PRESETS.map((p) => (
                  <Chip key={p.name} label={p.name} onPress={() => setDraft({ name: p.name, amount: p.amount, day: p.day })} />
                ))}
              </View>
              <TextField label="Bill name" value={draft.name} onChangeText={(name) => setDraft((d) => ({ ...d, name }))} />
              <TextField label="Amount" prefix="₹" value={draft.amount} keyboardType="decimal-pad" onChangeText={(amount) => setDraft((d) => ({ ...d, amount }))} />
              <DayPicker label="Due on the" value={draft.day} onChange={(day) => setDraft((d) => ({ ...d, day }))} />
              <Button title="Add bill" variant="secondary" onPress={addBill} />
              {bills.map((b, i) => (
                <View key={`${b.name}-${i}`} className="mt-3 flex-row items-center rounded-xl border-3 border-outline bg-surface px-4 py-3">
                  <View className="flex-1">
                    <Text className="text-base text-ink">{b.name}</Text>
                    <Text className="text-sm text-muted">
                      {formatINR(b.paise)} · due on the {ordinal(b.day)}
                    </Text>
                  </View>
                  <PressableScale scaleTo={0.8}
                    hitSlop={12}
                    accessibilityRole="button"
                    accessibilityLabel={`Remove ${b.name}`}
                    onPress={() => setBills((all) => all.filter((_, j) => j !== i))}>
                    <Trash2 size={20} color={colors.muted} />
                  </PressableScale>
                </View>
              ))}
            </>
          )}

          {error && (
            <Text accessibilityRole="alert" className="mt-4 text-[15px] text-danger">
              {error}
            </Text>
          )}

          <View className="mt-8 flex-row gap-3">
            {step > 0 && <Button title="Back" variant="secondary" className="flex-1" onPress={() => setStep((s) => s - 1)} />}
            {step < STEPS.length - 1 ? (
              <Button title={step === 2 && !income ? 'Skip' : 'Next'} className="flex-1" onPress={next} />
            ) : (
              <Button title="Finish" className="flex-1" loading={saving} onPress={finish} />
            )}
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

function Title({ text, sub }: { text: string; sub: string }) {
  return (
    <View className="mb-6">
      <Text className="text-2xl font-bold text-ink" accessibilityRole="header">
        {text}
      </Text>
      <Text className="mt-2 text-[15px] leading-5 text-muted">{sub}</Text>
    </View>
  );
}
