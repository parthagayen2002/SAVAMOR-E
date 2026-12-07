import { useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView } from 'react-native';

import { api } from '@/api/endpoints';
import { keys } from '@/api/queries';
import { useAuth } from '@/auth/AuthProvider';
import { Button, Card, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { Text } from '@/components/Text';

/** Settings → Recovery key: the password gets a new key, shown once on the key page. */
export default function NewRecoveryKeyScreen() {
  const queryClient = useQueryClient();
  const { showRecoveryKey } = useAuth();
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    if (!password) {
      setError('Enter your password.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await api.me.newRecoveryKey(password);
      await queryClient.invalidateQueries({ queryKey: keys.me });
      showRecoveryKey(res.recovery_key);
      router.replace('/recovery-key'); // its "I've saved it" goes back to Settings
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-12" keyboardShouldPersistTaps="handled">
        <Card className="mb-4">
          <Text className="text-sm leading-5 text-muted">
            Your new key replaces the old one. Enter your password to get it.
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
        <Button title="Get a new key" loading={busy} className="mt-4" onPress={submit} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
