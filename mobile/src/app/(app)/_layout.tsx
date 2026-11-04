import { Stack } from 'expo-router';

import { useTheme } from '@/theme/ThemeProvider';

export const unstable_settings = { initialRouteName: '(tabs)' };

export default function AppLayout() {
  const { colors } = useTheme();
  const header = {
    headerShown: true,
    headerStyle: { backgroundColor: colors.bg },
    headerTintColor: colors.ink,
    headerShadowVisible: false,
    contentStyle: { backgroundColor: colors.bg },
  } as const;
  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.bg } }}>
      <Stack.Screen name="(tabs)" />
      <Stack.Screen name="onboarding" options={{ gestureEnabled: false }} />
      <Stack.Screen name="expense/new" options={{ presentation: 'modal', ...header, title: 'Add expense' }} />
      <Stack.Screen name="expense/[id]" options={{ ...header, title: 'Edit expense' }} />
      <Stack.Screen name="budget" options={{ ...header, title: 'Budget & limits' }} />
      <Stack.Screen name="goals" options={{ ...header, title: 'Savings goals' }} />
      <Stack.Screen name="bills" options={{ ...header, title: 'Bills & subscriptions' }} />
      <Stack.Screen name="settings" options={{ ...header, title: 'Settings' }} />
    </Stack>
  );
}
