import { useQueryClient } from '@tanstack/react-query';
import { PiggyBank } from 'lucide-react-native';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { api } from '@/api/endpoints';
import { keys, useGoals } from '@/api/queries';
import type { SavingsGoal } from '@/api/types';
import { Badge, Button, Card, ProgressBar, TextField } from '@/components/ui/primitives';
import { EmptyState, ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { formatINR, paiseToInput, parseRupees } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';
import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';

type Draft = { name: string; target: string; monthly: string; saved: string };
const EMPTY: Draft = { name: '', target: '', monthly: '', saved: '' };

export default function GoalsScreen() {
  const goals = useGoals();
  const qc = useQueryClient();
  const toast = useToast();
  const { colors } = useTheme();
  const [editing, setEditing] = useState<SavingsGoal | 'new' | null>(null);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = () =>
    Promise.all([qc.invalidateQueries({ queryKey: keys.goals }), qc.invalidateQueries({ queryKey: keys.dashboard })]);

  const open = (g: SavingsGoal | 'new') => {
    setEditing(g);
    setError(null);
    setDraft(
      g === 'new'
        ? EMPTY
        : {
            name: g.name,
            target: paiseToInput(g.target_paise),
            monthly: g.monthly_contribution_paise ? paiseToInput(g.monthly_contribution_paise) : '',
            saved: g.saved_paise ? paiseToInput(g.saved_paise) : '',
          },
    );
  };

  const save = async () => {
    const target = parseRupees(draft.target);
    const monthly = draft.monthly.trim() ? parseRupees(draft.monthly) : 0;
    const saved = draft.saved.trim() ? parseRupees(draft.saved) : 0;
    if (!draft.name.trim() || target === null) return setError('Give the goal a name and a target amount');
    if (monthly === null || saved === null) return setError('Check the amounts');
    const body = { name: draft.name.trim(), target_paise: target, monthly_contribution_paise: monthly, saved_paise: saved };
    setBusy(true);
    try {
      if (editing === 'new') await api.goals.create(body);
      else if (editing) await api.goals.update(editing.id, body);
      await refresh();
      setEditing(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const remove = async (g: SavingsGoal) => {
    setBusy(true);
    try {
      await api.goals.remove(g.id);
      await refresh();
      setEditing(null);
      toast({ message: `Deleted “${g.name}”` });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (goals.isPending) {
    return (
      <View className="flex-1 gap-4 bg-bg p-4">
        <Skeleton height={90} />
        <Skeleton height={90} />
      </View>
    );
  }
  if (goals.error) return <ErrorState error={goals.error} onRetry={goals.refetch} />;

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="gap-3 p-4 pb-16" keyboardShouldPersistTaps="handled">
        {editing ? (
          <Card>
            <Text className="mb-4 text-lg font-semibold text-ink">{editing === 'new' ? 'New goal' : 'Edit goal'}</Text>
            <TextField label="Goal" value={draft.name} onChangeText={(name) => setDraft((d) => ({ ...d, name }))} placeholder="e.g. New laptop" />
            <TextField label="Target" prefix="₹" keyboardType="decimal-pad" value={draft.target} onChangeText={(target) => setDraft((d) => ({ ...d, target }))} />
            <TextField
              label="Put aside each month"
              prefix="₹"
              keyboardType="decimal-pad"
              value={draft.monthly}
              onChangeText={(monthly) => setDraft((d) => ({ ...d, monthly }))}
              hint="Used to check your income covers budget + savings."
            />
            <TextField label="Saved so far" prefix="₹" keyboardType="decimal-pad" value={draft.saved} onChangeText={(saved) => setDraft((d) => ({ ...d, saved }))} />
            {error && <Text className="mb-3 text-[15px] text-danger">{error}</Text>}
            <View className="flex-row gap-2">
              <Button title="Cancel" variant="secondary" className="flex-1" onPress={() => setEditing(null)} />
              <Button title="Save" className="flex-1" loading={busy} onPress={save} />
            </View>
            {editing !== 'new' && <Button title="Delete goal" variant="danger" className="mt-3" disabled={busy} onPress={() => remove(editing)} />}
          </Card>
        ) : (
          <Button title="Add a savings goal" onPress={() => open('new')} />
        )}

        {!editing && goals.data.length === 0 && (
          <EmptyState
            icon={<PiggyBank color={colors.accent} size={26} />}
            title="No goals yet"
            body="Savings goals sit outside your spending budget, so saving never eats into your daily allowance."
          />
        )}

        {!editing &&
          goals.data.map((g) => (
            <PressableScale scaleTo={0.97} haptic key={g.id} onPress={() => open(g)} accessibilityRole="button" accessibilityHint="Edit goal">
              <Card className="gap-2">
                <View className="flex-row items-center justify-between">
                  <Text className="text-base font-semibold text-ink">{g.name}</Text>
                  {g.is_synthetic && <Badge label="Demo" tone="warn" />}
                </View>
                <ProgressBar value={g.saved_paise / g.target_paise} />
                <Text className="text-sm text-muted">
                  {formatINR(g.saved_paise, { decimals: 0 })} of {formatINR(g.target_paise, { decimals: 0 })}
                  {g.monthly_contribution_paise ? ` · ${formatINR(g.monthly_contribution_paise, { decimals: 0 })}/month` : ''}
                </Text>
              </Card>
            </PressableScale>
          ))}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
