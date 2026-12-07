import { Stack } from 'expo-router';

import { APP_NAME } from '@/constants/brand';
import { AppLockGate } from '@/features/lock/AppLock';
import { useReminderSync } from '@/features/reminders/useReminders';
import { FONT } from '@/theme/fonts';
import { useTheme } from '@/theme/ThemeProvider';

export const unstable_settings = { anchor: '(tabs)' };

export default function AppLayout() {
  const { colors } = useTheme();
  useReminderSync();
  const header = {
    headerShown: true,
    headerStyle: { backgroundColor: colors.bg },
    headerTintColor: colors.ink,
    headerTitleStyle: { fontFamily: FONT.bold, fontWeight: 'normal' },
    headerShadowVisible: false,
    contentStyle: { backgroundColor: colors.bg },
  } as const;
  return (
    <AppLockGate>
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.bg } }}>
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="onboarding" options={{ gestureEnabled: false }} />
        <Stack.Screen name="recovery-key" options={{ gestureEnabled: false }} />
        <Stack.Screen name="expense/new" options={{ presentation: 'modal', ...header, title: 'Add expense' }} />
        <Stack.Screen name="expense/[id]" options={{ ...header, title: 'Edit expense' }} />
        <Stack.Screen name="budget" options={{ ...header, title: 'Budget & limits' }} />
        <Stack.Screen name="goals" options={{ ...header, title: 'Savings goals' }} />
        <Stack.Screen name="bills" options={{ ...header, title: 'Bills & subscriptions' }} />
        <Stack.Screen name="settings" options={{ ...header, title: 'Settings' }} />
        <Stack.Screen name="account/password" options={{ ...header, title: 'Change password' }} />
        <Stack.Screen name="account/recovery-key" options={{ ...header, title: 'Recovery key' }} />
        <Stack.Screen name="account/delete" options={{ ...header, title: 'Delete account' }} />
        <Stack.Screen name="import/index" options={{ ...header, title: 'Import' }} />
        <Stack.Screen name="import/[id]" options={{ ...header, title: 'Review import' }} />
        <Stack.Screen name="money" options={{ ...header, title: 'EMIs & insurance' }} />
        <Stack.Screen name="savings" options={{ ...header, title: 'My savings' }} />
        <Stack.Screen name="wishlist" options={{ ...header, title: 'Wishlist' }} />
        <Stack.Screen name="trip/new" options={{ presentation: 'modal', ...header, title: 'New trip' }} />
        <Stack.Screen name="trip/[id]/index" options={{ ...header, title: 'Trip' }} />
        <Stack.Screen name="trip/[id]/edit" options={{ ...header, title: 'Edit trip' }} />
        <Stack.Screen name="trip/[id]/expense" options={{ presentation: 'modal', ...header, title: 'Add trip expense' }} />
        <Stack.Screen name="about" options={{ ...header, title: `About ${APP_NAME}` }} />
      </Stack>
    </AppLockGate>
  );
}
