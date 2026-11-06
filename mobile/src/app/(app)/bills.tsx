import { useQueryClient } from '@tanstack/react-query';
import { Repeat, Trash2 } from 'lucide-react-native';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { api } from '@/api/endpoints';
import { keys, useBills, useCategories } from '@/api/queries';
import { DayPicker } from '@/components/DayPicker';
import { Badge, Button, Card, TextField } from '@/components/ui/primitives';
import { EmptyState, ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { ordinal } from '@/lib/dates';
import { formatINR, parseRupees } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';
import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';

export default function BillsScreen() {
  const bills = useBills();
  const categories = useCategories();
  const qc = useQueryClient();
  const toast = useToast();
  const { colors } = useTheme();
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState('');
  const [amount, setAmount] = useState('');
  const [day, setDay] = useState(5);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = () =>
    Promise.all([qc.invalidateQueries({ queryKey: keys.bills }), qc.invalidateQueries({ queryKey: keys.dashboard })]);

  const add = async () => {
    const paise = parseRupees(amount);
    const billsCategory = categories.data?.find((c) => c.name === 'Bills & subscriptions');
    if (!name.trim() || paise === null) return setError('Give the bill a name and an amount');
    if (!billsCategory) return setError('Categories are still loading');
    setBusy(true);
    try {
      await api.bills.create({ name: name.trim(), amount_paise: paise, category_id: billsCategory.id, due_day: day });
      await refresh();
      setAdding(false);
      setName('');
      setAmount('');
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const remove = async (id: string, label: string) => {
    try {
      await api.bills.remove(id);
      await refresh();
      toast({ message: `Removed ${label}. Past payments are kept.` });
    } catch (err) {
      toast({ message: errorMessage(err), tone: 'error' });
    }
  };

  if (bills.isPending) {
    return (
      <View className="flex-1 gap-4 bg-bg p-4">
        <Skeleton height={64} />
        <Skeleton height={64} />
      </View>
    );
  }
  if (bills.error) return <ErrorState error={bills.error} onRetry={bills.refetch} />;

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="gap-3 p-4 pb-16" keyboardShouldPersistTaps="handled">
        {adding ? (
          <Card>
            <TextField label="Bill name" value={name} onChangeText={setName} placeholder="e.g. Rent" />
            <TextField label="Amount" prefix="₹" keyboardType="decimal-pad" value={amount} onChangeText={setAmount} />
            <DayPicker label="Due every month on the" value={day} onChange={setDay} />
            {error && <Text className="mb-3 text-[15px] text-danger">{error}</Text>}
            <View className="flex-row gap-2">
              <Button title="Cancel" variant="secondary" className="flex-1" onPress={() => setAdding(false)} />
              <Button title="Add bill" className="flex-1" loading={busy} onPress={add} />
            </View>
          </Card>
        ) : (
          <Button title="Add a bill" onPress={() => setAdding(true)} />
        )}

        {bills.data.length === 0 && !adding && (
          <EmptyState
            icon={<Repeat color={colors.accent} size={26} />}
            title="No bills yet"
            body="Add rent, hostel fees and subscriptions. Their money is kept aside before Safe to Spend is worked out."
          />
        )}

        {bills.data.map((b) => (
          <Card key={b.id} className="flex-row items-center gap-3 py-3">
            <View className="flex-1">
              <View className="flex-row items-center gap-2">
                <Text className="text-base text-ink">{b.name}</Text>
                {b.is_synthetic && <Badge label="Demo" tone="warn" />}
              </View>
              <Text className="text-sm text-muted">
                {formatINR(b.amount_paise)} · {b.frequency === 'monthly' ? `every month on the ${ordinal(b.due_day)}` : b.frequency}
              </Text>
            </View>
            <PressableScale scaleTo={0.8}
              onPress={() => remove(b.id, b.name)}
              hitSlop={12}
              accessibilityRole="button"
              accessibilityLabel={`Remove ${b.name}`}
              className="h-11 w-11 items-center justify-center">
              <Trash2 size={20} color={colors.muted} />
            </PressableScale>
          </Card>
        ))}
        <Text className="mt-2 text-center text-sm text-faint">Mark bills as paid from the Home screen.</Text>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
