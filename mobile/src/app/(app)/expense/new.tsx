import { router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { useCategories, useCreateExpense } from '@/api/queries';
import { Segmented } from '@/components/ui/primitives';
import { useToast } from '@/components/ui/Toast';
import { errorMessage } from '@/components/ui/states';
import { ExpenseEditor } from '@/features/expense/ExpenseEditor';
import { TypeItPanel } from '@/features/expense/TypeItPanel';
import { formatINR } from '@/lib/money';

/**
 * Quick add: "+" → type amount → tap category. Saved. Or "Type it": several at once in words, or
 * "Say it": the same, spoken.
 */
export default function NewExpenseScreen() {
  const create = useCreateExpense();
  const categories = useCategories();
  const toast = useToast();
  const [mode, setMode] = useState<'tap' | 'type' | 'say'>('tap');

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-12" keyboardShouldPersistTaps="handled">
        <View className="mb-4">
          <Segmented
            value={mode}
            onChange={setMode}
            options={[
              { value: 'tap', label: 'Tap' },
              { value: 'type', label: 'Type it ✍️' },
              { value: 'say', label: 'Say it 🎤' },
            ]}
          />
        </View>
        {mode === 'tap' ? (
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
        ) : (
          <TypeItPanel key={mode} voice={mode === 'say'} />
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
