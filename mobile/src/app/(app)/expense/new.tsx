import { router } from 'expo-router';
import { KeyboardAvoidingView, Platform, ScrollView } from 'react-native';

import { useCategories, useCreateExpense } from '@/api/queries';
import { useToast } from '@/components/ui/Toast';
import { errorMessage } from '@/components/ui/states';
import { ExpenseEditor } from '@/features/expense/ExpenseEditor';
import { formatINR } from '@/lib/money';

/** Quick add: "+" → type amount → tap category. Saved. */
export default function NewExpenseScreen() {
  const create = useCreateExpense();
  const categories = useCategories();
  const toast = useToast();

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-12" keyboardShouldPersistTaps="handled">
        <ExpenseEditor
          mode="quick"
          saving={create.isPending}
          onSubmit={(value) =>
            create.mutate(value, {
              onSuccess: (e) => {
                const category = categories.data?.find((c) => c.id === e.category_id)?.name ?? e.category_name;
                toast({ message: `Saved ${formatINR(e.amount_paise)} · ${category}`, tone: 'success' });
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
