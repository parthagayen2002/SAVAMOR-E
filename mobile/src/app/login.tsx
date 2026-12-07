import { Link, router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useAuth } from '@/auth/AuthProvider';
import { BrandHeader, CompactCredit } from '@/components/brand';
import { ServerAddress } from '@/components/ServerAddress';
import { Button, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { Text } from '@/components/Text';

export default function LoginScreen() {
  const { signIn } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    if (!email.trim() || !password) {
      setError('Enter your email and password.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await signIn(email, password);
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
          <View className="mb-8 mt-6">
            <BrandHeader />
            <Text className="mt-3 text-center text-sm text-muted">Know what you can spend today — and why.</Text>
          </View>
          <TextField
            label="Email"
            value={email}
            onChangeText={setEmail}
            autoCapitalize="none"
            autoComplete="email"
            keyboardType="email-address"
            textContentType="emailAddress"
            returnKeyType="next"
          />
          <TextField
            label="Password"
            value={password}
            onChangeText={setPassword}
            secureTextEntry
            autoComplete="password"
            textContentType="password"
            returnKeyType="go"
            onSubmitEditing={submit}
          />
          <Button
            title="Forgot password?"
            variant="ghost"
            className="-mt-2 mb-2 self-end"
            onPress={() => router.push('/forgot-password')}
          />
          {error && (
            <Text accessibilityRole="alert" className="mb-3 text-[15px] text-danger">
              {error}
            </Text>
          )}
          <Button title="Sign in" loading={busy} onPress={submit} />
          <Link href="/register" asChild>
            <Button title="Create an account" variant="ghost" className="mt-2" />
          </Link>
          {__DEV__ && <ServerAddress />}
        </ScrollView>
        {/* Pinned, so it's visible without scrolling. */}
        <CompactCredit />
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
