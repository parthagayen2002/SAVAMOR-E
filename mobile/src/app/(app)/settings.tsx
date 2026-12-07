import { router, useFocusEffect } from 'expo-router';
import { ChevronRight, KeyRound, ShieldCheck } from 'lucide-react-native';
import { useCallback, useState } from 'react';
import { Alert, ScrollView, View } from 'react-native';

import { api } from '@/api/endpoints';
import { useDashboard, useInvalidateAll, useMe } from '@/api/queries';
import { useAuth } from '@/auth/AuthProvider';
import { DayPicker } from '@/components/DayPicker';
import { ServerAddress } from '@/components/ServerAddress';
import { Button, Card, ListRow, Segmented, SectionTitle } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { AiWordingCard } from '@/features/insights/AiWordingCard';
import { LockSettingCard } from '@/features/lock/LockSettingCard';
import { ReminderSettingsCard } from '@/features/reminders/ReminderControls';
import { useTheme, type ThemePreference } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';

export default function SettingsScreen() {
  const { preference, setPreference, colors } = useTheme();
  const { signOut, user, recoveryKey } = useAuth();
  const me = useMe();
  const dashboard = useDashboard();
  const invalidateAll = useInvalidateAll();
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);

  // A new key still waits (back was pressed on its page): show it again, as Home does, so
  // "I've saved it" stays the only way past it.
  useFocusEffect(
    useCallback(() => {
      if (recoveryKey) router.push('/recovery-key');
    }, [recoveryKey]),
  );

  const cycleDay = me.data?.cycle_start_day ?? user?.cycle_start_day ?? 1;
  const keySubtitle = me.data ? (me.data.has_recovery_key ? 'Set up' : 'Not set up') : undefined;

  const icon = (Icon: typeof KeyRound) => (
    <View className="h-10 w-10 items-center justify-center rounded-xl border-2 border-outline bg-accent-soft">
      <Icon size={20} color={colors.accent} />
    </View>
  );
  const chevron = <ChevronRight size={18} color={colors.faint} />;

  const run = async (key: string, fn: () => Promise<unknown>, done: string) => {
    setBusy(key);
    try {
      await fn();
      await invalidateAll();
      toast({ message: done, tone: 'success' });
    } catch (err) {
      toast({ message: errorMessage(err), tone: 'error' });
    } finally {
      setBusy(null);
    }
  };

  const confirmWipe = () =>
    Alert.alert('Remove demo data?', 'All synthetic expenses, bills, goals and budgets are deleted. Your real data stays.', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Remove', style: 'destructive', onPress: () => run('wipe', api.demo.wipe, 'Demo data removed') },
    ]);

  return (
    <ScrollView className="flex-1 bg-bg" contentContainerClassName="p-4 pb-16">
      <SectionTitle>Appearance</SectionTitle>
      <Segmented<ThemePreference>
        value={preference}
        onChange={setPreference}
        options={[
          { value: 'dark', label: 'Dark' },
          { value: 'light', label: 'Light' },
          { value: 'system', label: 'System' },
        ]}
      />

      <SectionTitle>Budget cycle</SectionTitle>
      <Card>
        <DayPicker
          label="My month starts on the"
          value={cycleDay}
          onChange={(d) => run('cycle', () => api.me.update({ cycle_start_day: d }), 'Cycle start updated')}
        />
        <Text className="text-xs text-faint">Pick your payday so each cycle runs from one payday to the next.</Text>
      </Card>

      <SectionTitle>Security</SectionTitle>
      <LockSettingCard />
      <Card className="mt-4 py-1">
        <ListRow
          title="Change password"
          left={icon(KeyRound)}
          right={chevron}
          onPress={() => router.push('/account/password')}
        />
        <ListRow
          title="Recovery key"
          subtitle={keySubtitle}
          left={icon(ShieldCheck)}
          right={chevron}
          onPress={() => router.push('/account/recovery-key')}
        />
      </Card>

      <SectionTitle>Reminders</SectionTitle>
      <ReminderSettingsCard />

      <SectionTitle>Insights</SectionTitle>
      <AiWordingCard />

      <SectionTitle>Demo data</SectionTitle>
      <Card className="gap-3">
        <Text className="text-sm leading-5 text-muted">
          {dashboard.data?.has_synthetic_data
            ? 'This account has synthetic demo data. It is marked “Demo” everywhere.'
            : 'Fill an empty account with 4 months of realistic synthetic data, clearly marked as demo.'}
        </Text>
        {dashboard.data?.has_synthetic_data ? (
          <Button title="Remove demo data" variant="danger" loading={busy === 'wipe'} onPress={confirmWipe} />
        ) : (
          <View className="flex-row gap-2">
            <Button
              title="Student"
              variant="secondary"
              className="flex-1"
              loading={busy === 'student'}
              onPress={() => run('student', () => api.demo.seed('student'), 'Demo data loaded')}
            />
            <Button
              title="Professional"
              variant="secondary"
              className="flex-1"
              loading={busy === 'pro'}
              onPress={() => run('pro', () => api.demo.seed('young_professional'), 'Demo data loaded')}
            />
          </View>
        )}
      </Card>

      {__DEV__ && (
        <>
          <SectionTitle>Connection</SectionTitle>
          <Card>
            <ServerAddress />
          </Card>
        </>
      )}

      <SectionTitle>Account</SectionTitle>
      <Card className="gap-3">
        <Text className="text-[15px] text-muted">Signed in as {me.data?.email ?? user?.email ?? '…'}</Text>
        <Button title="Sign out" variant="secondary" onPress={signOut} />
        <Button title="Delete my account" variant="danger" onPress={() => router.push('/account/delete')} />
      </Card>
    </ScrollView>
  );
}
