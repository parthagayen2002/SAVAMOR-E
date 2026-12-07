import * as Clipboard from 'expo-clipboard';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useAuth } from '@/auth/AuthProvider';
import { Button, Card } from '@/components/ui/primitives';
import { useToast } from '@/components/ui/Toast';
import { Text } from '@/components/Text';

/**
 * Shows a new recovery key once: after sign-up, after a reset, or after "Get a new key". The key
 * lives only in memory (AuthProvider); Home sends the user back here until they tap "I've saved it".
 */
export default function RecoveryKeyScreen() {
  const toast = useToast();
  const { recoveryKey, recoveryKeyReason, clearRecoveryKey } = useAuth();
  // Held for this page, so its text stays while it animates away after "I've saved it".
  const [shown] = useState({ key: recoveryKey, reason: recoveryKeyReason });

  // Nothing waiting (a reload on web): there is nothing to show.
  useEffect(() => {
    if (!shown.key) router.replace('/');
  }, [shown.key]);

  if (!shown.key) return <SafeAreaView className="flex-1 bg-bg" />;
  const key = shown.key;

  const copy = async () => {
    // On the web the copy can fail (no clipboard access); then say so, and the key stays on screen.
    const copied = await Clipboard.setStringAsync(key).catch(() => false);
    if (copied) toast({ message: 'Copied', tone: 'success' });
    else toast({ message: "Couldn't copy. Write the key down instead.", tone: 'error' });
  };

  const done = () => {
    clearRecoveryKey();
    if (router.canGoBack()) router.back();
    else router.replace('/');
  };

  return (
    <SafeAreaView className="flex-1 bg-bg">
      <ScrollView contentContainerClassName="flex-grow justify-center px-6 pb-6 pt-10">
        <Card>
          <Text className="text-lg font-bold text-ink">Save your recovery key</Text>
          <Text className="mt-2 text-[15px] leading-6 text-muted">
            If you forget your password, this key is the only way back into your account. We can&apos;t show it again.
          </Text>
          {shown.reason === 'replaced' && (
            <Text className="mt-2 text-[15px] leading-6 text-muted">Your old key no longer works</Text>
          )}
          <Text className="mt-4 text-center text-3xl font-bold text-ink" selectable>
            {key}
          </Text>
          <Button title="Copy" variant="secondary" className="mt-4" onPress={copy} />
        </Card>
        <Button title="I've saved it" className="mt-6" onPress={done} />
      </ScrollView>
    </SafeAreaView>
  );
}
