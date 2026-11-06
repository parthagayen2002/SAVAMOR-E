import { router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, TextInput, View } from 'react-native';

import { api } from '@/api/endpoints';
import { useBudget, useCategories, useInvalidateAll } from '@/api/queries';
import type { BudgetPlan, Category } from '@/api/types';
import { Art } from '@/components/Art';
import { Button, Card, DemoBadge, SectionTitle, TextField } from '@/components/ui/primitives';
import { ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { formatINR, paiseToInput, parseRupees } from '@/lib/money';
import { categoryVisual } from '@/lib/visuals';
import { FONT } from '@/theme/fonts';
import { useTheme } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';

/** Loads the current plan, then mounts the form already filled in (no setState-in-effect). */
export default function BudgetScreen() {
  const budget = useBudget();
  const categories = useCategories();

  if (budget.isPending || categories.isPending) {
    return (
      <View className="flex-1 gap-4 bg-bg p-4">
        <Skeleton height={72} />
        <Skeleton height={300} />
      </View>
    );
  }
  if (budget.error || categories.error) {
    return (
      <ErrorState
        error={budget.error ?? categories.error}
        onRetry={() => {
          budget.refetch();
          categories.refetch();
        }}
      />
    );
  }
  return <BudgetForm plan={budget.data} categories={categories.data} />;
}

function BudgetForm({ plan, categories }: { plan: BudgetPlan | null; categories: Category[] }) {
  const invalidateAll = useInvalidateAll();
  const toast = useToast();
  const { colors } = useTheme();

  const [amount, setAmount] = useState(plan ? paiseToInput(plan.budget_paise) : '');
  const [limits, setLimits] = useState<Record<string, string>>(() =>
    Object.fromEntries(plan?.category_limits.map((l) => [l.category_id, paiseToInput(l.limit_paise)]) ?? []),
  );
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const limitEntries = Object.entries(limits).filter(([, v]) => v.trim() !== '');
  const limitsTotal = limitEntries.reduce((sum, [, v]) => sum + (parseRupees(v) ?? 0), 0);
  const budgetPaise = parseRupees(amount);

  const save = async () => {
    if (budgetPaise === null) return setError('Enter your monthly spending budget');
    const parsed = limitEntries.map(([category_id, v]) => ({ category_id, limit_paise: parseRupees(v) }));
    if (parsed.some((l) => l.limit_paise === null)) return setError('One of the category limits isn’t a valid amount');
    setSaving(true);
    setError(null);
    try {
      const plan = await api.budget.save({
        budget_paise: budgetPaise,
        category_limits: parsed.map((l) => ({ category_id: l.category_id, limit_paise: l.limit_paise! })),
      });
      await invalidateAll();
      toast({ message: plan.warnings[0]?.message ?? 'Budget saved', tone: plan.warnings.length ? 'neutral' : 'success' });
      router.back();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-16" keyboardShouldPersistTaps="handled">
        {plan?.is_synthetic && (
          <View className="mb-3">
            <DemoBadge />
          </View>
        )}
        <TextField
          label="Monthly spending budget"
          big
          prefix="₹"
          value={amount}
          onChangeText={setAmount}
          keyboardType="decimal-pad"
          hint="Applies from the start of the current cycle. Past cycles keep their budget."
        />

        <SectionTitle>Category limits (optional)</SectionTitle>
        <Card className="gap-1 p-2">
          {categories.map((c) => (
            <View key={c.id} className="min-h-[56px] flex-row items-center gap-3 px-2">
              <Art visual={categoryVisual(c.name, c.icon)} size={36} />
              <Text className="flex-1 text-base text-ink">{c.name}</Text>
              <View className="w-32 flex-row items-center rounded-xl border-3 border-outline bg-surface px-3">
                <Text className="text-muted">₹</Text>
                <TextInput
                  value={limits[c.id] ?? ''}
                  onChangeText={(v) => setLimits((l) => ({ ...l, [c.id]: v }))}
                  placeholder="No limit"
                  placeholderTextColor={colors.faint}
                  keyboardType="decimal-pad"
                  accessibilityLabel={`${c.name} limit`}
                  className="min-h-[44px] min-w-0 flex-1 pl-1 text-right text-base text-ink"
                  style={{ fontFamily: FONT.semibold, fontWeight: 'normal' }}
                />
              </View>
            </View>
          ))}
        </Card>
        {budgetPaise !== null && limitsTotal > 0 && (
          <Text className={`mt-2 text-sm ${limitsTotal > budgetPaise ? 'text-warn' : 'text-muted'}`}>
            Limits add up to {formatINR(limitsTotal, { decimals: 0 })} of {formatINR(budgetPaise, { decimals: 0 })}
            {limitsTotal > budgetPaise ? ' — more than your budget.' : '.'}
          </Text>
        )}

        {error && (
          <Text accessibilityRole="alert" className="mt-4 text-[15px] text-danger">
            {error}
          </Text>
        )}
        <Button title="Save budget" className="mt-6" loading={saving} onPress={save} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
