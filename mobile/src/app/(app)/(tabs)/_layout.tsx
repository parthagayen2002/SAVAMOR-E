import * as Haptics from 'expo-haptics';
import { router, Tabs } from 'expo-router';
import { Calculator, ChartLine, House, Menu, Plus, ReceiptText } from 'lucide-react-native';
import { Pressable, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useTheme } from '@/theme/ThemeProvider';

// Icon (22) + label (11pt) + spacing need ~52 px above the padding; 60 clipped the labels.
const TAB_BAR_HEIGHT = 66;

export default function TabsLayout() {
  const { colors } = useTheme();
  const insets = useSafeAreaInsets();
  return (
    <View className="flex-1 bg-bg">
      <Tabs
        screenOptions={{
          headerShown: false,
          tabBarActiveTintColor: colors.accent,
          tabBarInactiveTintColor: colors.muted,
          tabBarLabelStyle: { fontSize: 11, fontWeight: '600' },
          tabBarStyle: {
            backgroundColor: colors.surface,
            borderTopColor: colors.line,
            height: TAB_BAR_HEIGHT + insets.bottom,
            paddingTop: 6,
            paddingBottom: Math.max(insets.bottom, 8),
          },
        }}>
        <Tabs.Screen name="index" options={{ title: 'Home', tabBarIcon: ({ color }) => <House color={color} size={22} /> }} />
        <Tabs.Screen
          name="transactions"
          options={{ title: 'Transactions', tabBarIcon: ({ color }) => <ReceiptText color={color} size={22} /> }}
        />
        <Tabs.Screen name="insights" options={{ title: 'Insights', tabBarIcon: ({ color }) => <ChartLine color={color} size={22} /> }} />
        <Tabs.Screen
          name="simulator"
          options={{ title: 'Simulator', tabBarIcon: ({ color }) => <Calculator color={color} size={22} /> }}
        />
        <Tabs.Screen name="more" options={{ title: 'More', tabBarIcon: ({ color }) => <Menu color={color} size={22} /> }} />
      </Tabs>

      {/* Quick add: one tap from every tab, in thumb reach. */}
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="Add expense"
        onPress={() => {
          Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => undefined);
          router.push('/expense/new');
        }}
        className="absolute right-5 h-16 w-16 items-center justify-center rounded-full bg-accent active:opacity-85"
        style={{
          bottom: TAB_BAR_HEIGHT + insets.bottom + 16,
          elevation: 6,
          shadowColor: '#000',
          shadowOpacity: 0.3,
          shadowRadius: 8,
          shadowOffset: { width: 0, height: 4 },
        }}>
        <Plus color={colors['on-accent']} size={30} strokeWidth={2.5} />
      </Pressable>
    </View>
  );
}
