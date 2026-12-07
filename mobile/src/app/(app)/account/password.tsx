import { router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView } from 'react-native';

import { ApiError } from '@/api/client';
import { useAuth } from '@/auth/AuthProvider';
import { Button, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { Text } from '@/components/Text';
import { newPasswordError } from '@/features/account/rules';

/** Signed in: a new password. The server signs out the other devices; this one stays signed in. */
export default function ChangePasswordScreen() {
  const { changePassword } = useAuth();
  const toast = useToast();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  // The server's "same as the old one" answer, shown under the new password until it changes.
  const [sameError, setSameError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const nextError = newPasswordError(next) ?? sameError;

  const submit = async () => {
    if (!current || next.length < 8 || newPasswordError(next)) {
      setError('Enter your current password and a new password of at least 8 characters.');
      return;
    }
    setBusy(true);
    setError(null);
    setSameError(null);
    try {
      await changePassword(current, next);
      toast({ message: 'Password changed. Your other devices are signed out.', tone: 'success' });
      router.back();
    } catch (err) {
      if (err instanceof ApiError && err.code === 'same_password') setSameError(err.message);
      else setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-12" keyboardShouldPersistTaps="handled">
        <TextField
          label="Current password"
          value={current}
          onChangeText={setCurrent}
          secureTextEntry
          autoComplete="password"
        />
        <TextField
          label="New password"
          value={next}
          onChangeText={(text) => {
            setNext(text);
            setSameError(null);
          }}
          secureTextEntry
          autoComplete="new-password"
          error={nextError}
          hint="At least 8 characters"
        />
        {error && (
          <Text accessibilityRole="alert" className="mb-3 text-[15px] text-danger">
            {error}
          </Text>
        )}
        <Button title="Change password" loading={busy} className="mt-4" onPress={submit} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
