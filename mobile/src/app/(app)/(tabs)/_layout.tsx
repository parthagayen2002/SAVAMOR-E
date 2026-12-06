import * as Haptics from 'expo-haptics';
import { router, Tabs, usePathname } from 'expo-router';
import { Calculator, ChartLine, House, Luggage, Menu, Plus, ReceiptText, type LucideIcon } from 'lucide-react-native';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Pop, PressableScale, tick } from '@/components/motion';
import { FONT } from '@/theme/fonts';
import { useTheme } from '@/theme/ThemeProvider';

// Icon pill (30) + label (11pt) + spacing; 60 clipped the labels.
const TAB_BAR_HEIGHT = 68;

export default function TabsLayout() {
  const { colors, shadow } = useTheme();
  const insets = useSafeAreaInsets();
  // Trip spending is added from the trip itself, so the quick add stays off the Trips tab.
  const onTrips = usePathname() === '/trips';

  return (
    <View className="flex-1 bg-bg">
      <Tabs
        screenListeners={{ tabPress: () => tick() }}
        screenOptions={{
          headerShown: false,
          tabBarActiveTintColor: colors.ink,
          tabBarInactiveTintColor: colors.muted,
          tabBarLabelStyle: { fontSize: 11, fontFamily: FONT.semibold, fontWeight: 'normal', marginTop: 2 },
          tabBarStyle: {
            backgroundColor: colors.surface,
            borderTopColor: colors.outline,
            borderTopWidth: 2.5,
            height: TAB_BAR_HEIGHT + insets.bottom,
            paddingTop: 6,
            paddingBottom: Math.max(insets.bottom, 8),
          },
        }}>
        <Tabs.Screen name="index" options={{ title: 'Home', tabBarIcon: ({ focused }) => <TabIcon Icon={House} focused={focused} /> }} />
        <Tabs.Screen name="transactions" options={{ title: 'Spends', tabBarIcon: ({ focused }) => <TabIcon Icon={ReceiptText} focused={focused} /> }} />
        <Tabs.Screen name="insights" options={{ title: 'Insights', tabBarIcon: ({ focused }) => <TabIcon Icon={ChartLine} focused={focused} /> }} />
        <Tabs.Screen name="simulator" options={{ title: 'Simulator', tabBarIcon: ({ focused }) => <TabIcon Icon={Calculator} focused={focused} /> }} />
        <Tabs.Screen name="trips" options={{ title: 'Trips', tabBarIcon: ({ focused }) => <TabIcon Icon={Luggage} focused={focused} /> }} />
        <Tabs.Screen name="more" options={{ title: 'More', tabBarIcon: ({ focused }) => <TabIcon Icon={Menu} focused={focused} /> }} />
      </Tabs>

      {/* Quick add: one tap from every tab but Trips, in thumb reach. */}
      {!onTrips && (
      <PressableScale
        accessibilityRole="button"
        accessibilityLabel="Add expense"
        scaleTo={0.88}
        spin={90}
        onPress={() => {
          Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => undefined);
          router.push('/expense/new');
        }}
        containerStyle={{ position: 'absolute', right: 20, bottom: TAB_BAR_HEIGHT + insets.bottom + 16 }}
        className="h-16 w-16 items-center justify-center rounded-2xl border-3 border-outline bg-mint"
        style={shadow.card}>
        <Plus color={colors['on-accent']} size={32} strokeWidth={3} />
      </PressableScale>
      )}
    </View>
  );
}

/** Active tab: the icon sits in an outlined mint pill (it pops and wiggles in when you switch). */
function TabIcon({ Icon, focused }: { Icon: LucideIcon; focused: boolean }) {
  const { colors } = useTheme();
  return (
    <Pop trigger={focused} only={focused} wiggle>
      <View
      style={{
        paddingHorizontal: 12,
        paddingVertical: 3,
        borderRadius: 12,
        borderWidth: 2,
        borderColor: focused ? colors.outline : 'transparent',
        backgroundColor: focused ? colors.mint : 'transparent',
      }}>
      <Icon color={focused ? colors['on-accent'] : colors.muted} size={21} strokeWidth={2.4} />
      </View>
    </Pop>
  );
}
