import { useState } from 'react';
import { Alert, ScrollView, View } from 'react-native';

import { api } from '@/api/endpoints';
import { useDashboard, useInvalidateAll, useMe } from '@/api/queries';
import { useAuth } from '@/auth/AuthProvider';
import { DayPicker } from '@/components/DayPicker';
import { ServerAddress } from '@/components/ServerAddress';
import { Button, Card, Segmented, SectionTitle } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { AiWordingCard } from '@/features/insights/AiWordingCard';
import { LockSettingCard } from '@/features/lock/LockSettingCard';
import { ReminderSettingsCard } from '@/features/reminders/ReminderControls';
import { useTheme, type ThemePreference } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';

export default function SettingsScreen() {
  const { preference, setPreference } = useTheme();
  const { signOut, user } = useAuth();
  const me = useMe();
  const dashboard = useDashboard();
  const invalidateAll = useInvalidateAll();
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);

  const cycleDay = me.data?.cycle_start_day ?? user?.cycle_start_day ?? 1;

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
      </Card>
    </ScrollView>
  );
}
