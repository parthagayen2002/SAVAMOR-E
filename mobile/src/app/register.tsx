import { router } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useAuth } from '@/auth/AuthProvider';
import { BrandHeader, DeveloperCredit } from '@/components/brand';
import { ServerAddress } from '@/components/ServerAddress';
import { Button, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { Text } from '@/components/Text';

/** bcrypt on the server only uses the first 72 bytes, so the API rejects longer passwords. */
function byteLength(s: string) {
  return new TextEncoder().encode(s).length;
}

export default function RegisterScreen() {
  const { signUp } = useAuth();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const passwordError =
    password.length > 0 && password.length < 8
      ? 'At least 8 characters'
      : byteLength(password) > 72
        ? 'Too long (max 72 bytes)'
        : null;

  const submit = async () => {
    if (!email.trim() || password.length < 8 || passwordError) {
      setError('Enter an email and a password of at least 8 characters.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await signUp(email, password, name); // the app then opens onboarding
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
            <Text className="text-2xl font-bold text-ink">Create your account</Text>
            <Text className="mt-2 text-base text-muted">Takes a minute. Your data stays private to you.</Text>
          </View>
          <TextField label="Name (optional)" value={name} onChangeText={setName} autoComplete="name" />
          <TextField
            label="Email"
            value={email}
            onChangeText={setEmail}
            autoCapitalize="none"
            autoComplete="email"
            keyboardType="email-address"
          />
          <TextField
            label="Password"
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
          <Button title="Create account" loading={busy} onPress={submit} />
          <Button title="I already have an account" variant="ghost" className="mt-2" onPress={() => (router.canGoBack() ? router.back() : router.replace('/login'))} />
          <ServerAddress />
          <DeveloperCredit withInstagram />
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
