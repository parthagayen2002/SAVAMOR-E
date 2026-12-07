import { router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useAuth } from '@/auth/AuthProvider';
import { BrandHeader } from '@/components/brand';
import { ServerAddress } from '@/components/ServerAddress';
import { Button, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { Text } from '@/components/Text';
import { newPasswordError } from '@/features/account/rules';

/** Signed out: the recovery key saved at sign-up sets a new password. No email is sent. */
export default function ForgotPasswordScreen() {
  const { recover } = useAuth();
  const [email, setEmail] = useState('');
  const [key, setKey] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const passwordError = newPasswordError(password);

  const submit = async () => {
    if (!email.trim() || !key.trim() || password.length < 8 || passwordError) {
      setError('Enter your email, your recovery key and a new password of at least 8 characters.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await recover(email, key, password); // signed in: Home then shows the new key
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <SafeAreaView className="flex-1 bg-bg">
      <KeyboardAvoidingView className="flex-1" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView contentContainerClassName="flex-grow justify-center px-6 pb-6" keyboardShouldPersistTaps="handled">
          <View className="mb-6 mt-6">
            <BrandHeader logoSize={64} wordmarkSize={34} />
          </View>
          <View className="mb-6">
            <Text className="text-2xl font-bold text-ink">Reset your password</Text>
            <Text className="mt-2 text-base text-muted">
              Enter your email, the recovery key you saved when you signed up, and a new password.
            </Text>
          </View>
          <TextField
            label="Email"
            value={email}
            onChangeText={setEmail}
            autoCapitalize="none"
            autoComplete="email"
            keyboardType="email-address"
          />
          <TextField
            label="Recovery key"
            value={key}
            onChangeText={setKey}
            autoCapitalize="characters"
            autoCorrect={false}
            autoComplete="off"
            placeholder="XXXX-XXXX-XXXX"
          />
          <TextField
            label="New password"
            value={password}
            onChangeText={setPassword}
            secureTextEntry
            autoComplete="new-password"
            error={passwordError}
            hint="At least 8 characters"
          />
          {error && (
            <Text accessibilityRole="alert" className="mb-3 text-[15px] text-danger">
              {error}
            </Text>
          )}
          <Button title="Reset password" loading={busy} onPress={submit} />
          <Button
            title="Back to sign in"
            variant="ghost"
            className="mt-2"
            onPress={() => (router.canGoBack() ? router.back() : router.replace('/login'))}
          />
          <Text className="mt-3 text-center text-sm text-muted">
            Lost your recovery key too? The account can&apos;t be recovered. You can create a new account.
          </Text>
          {__DEV__ && <ServerAddress />}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
