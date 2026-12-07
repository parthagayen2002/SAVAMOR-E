import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView } from 'react-native';

import { useAuth } from '@/auth/AuthProvider';
import { Button, Card, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { Text } from '@/components/Text';
import { confirmDestructive } from '@/features/trips/confirm';

/** Settings → Delete my account. With the right password everything goes, and the app shows login. */
export default function DeleteAccountScreen() {
  const { deleteAccount } = useAuth();
  const toast = useToast();
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      await deleteAccount(password); // signed out here: the guard shows /login
      toast({ message: 'Your account was deleted.' });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const ask = () => {
    if (!password) {
      setError('Enter your password.');
      return;
    }
    confirmDestructive('Delete your account?', "Everything is deleted and can't be undone.", 'Delete', () => {
      void run();
    });
  };

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-12" keyboardShouldPersistTaps="handled">
        <Card className="mb-4">
          <Text className="text-sm leading-5 text-muted">
            This deletes your account and everything in it: spends, budgets, bills, goals, savings, trips and imports. It
            can&apos;t be undone.
          </Text>
        </Card>
        <TextField
          label="Password"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoComplete="password"
        />
        {error && (
          <Text accessibilityRole="alert" className="mb-3 text-[15px] text-danger">
            {error}
          </Text>
        )}
        <Button title="Delete my account" variant="danger" loading={busy} className="mt-4" onPress={ask} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
