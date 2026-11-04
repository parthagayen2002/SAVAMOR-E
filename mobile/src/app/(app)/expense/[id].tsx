import { router, useLocalSearchParams } from 'expo-router';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { useDeleteExpense, useExpense, useRestoreExpense, useUpdateExpense } from '@/api/queries';
import { DemoBadge } from '@/components/ui/primitives';
import { ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { ExpenseEditor } from '@/features/expense/ExpenseEditor';
import { formatINR } from '@/lib/money';

export default function EditExpenseScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const expense = useExpense(id);
  const update = useUpdateExpense(id);
  const remove = useDeleteExpense();
  const restore = useRestoreExpense();
  const toast = useToast();

  if (expense.isPending) {
    return (
      <View className="flex-1 gap-4 bg-bg p-4">
        <Skeleton height={72} />
        <Skeleton height={44} />
        <Skeleton height={44} />
      </View>
    );
  }
  if (expense.error) return <ErrorState error={expense.error} onRetry={expense.refetch} />;
  const e = expense.data;

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-12" keyboardShouldPersistTaps="handled">
        {e.is_synthetic && (
          <View className="mb-3">
            <DemoBadge />
          </View>
        )}
        <ExpenseEditor
          key={e.updated_at}
          mode="edit"
          initial={e}
          saving={update.isPending}
          onSubmit={({ spent_on, ...rest }) =>
            update.mutate(
              { ...rest, ...(spent_on ? { spent_on } : {}) },
              {
                onSuccess: () => {
                  toast({ message: 'Saved', tone: 'success' });
                  router.back();
                },
                onError: (err) => toast({ message: errorMessage(err), tone: 'error' }),
              },
            )
          }
          onDelete={() =>
            remove.mutate(e.id, {
              onSuccess: () => {
                toast({
                  message: `Deleted ${formatINR(e.amount_paise)}`,
                  actionLabel: 'Undo',
                  onAction: () => restore.mutate(e.id),
                });
                router.back();
              },
              onError: (err) => toast({ message: errorMessage(err), tone: 'error' }),
            })
          }
        />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
