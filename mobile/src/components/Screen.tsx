import { RefreshControl, ScrollView, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useTheme } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';

/** Scrollable page with safe-area padding, optional pull-to-refresh and room for the FAB. */
export function Screen({
  children,
  title,
  right,
  refreshing,
  onRefresh,
  scroll = true,
  edges = ['top'],
}: {
  children: React.ReactNode;
  title?: string;
  right?: React.ReactNode;
  refreshing?: boolean;
  onRefresh?: () => void;
  scroll?: boolean;
  edges?: ('top' | 'bottom')[];
}) {
  const { colors } = useTheme();
  const header = title ? (
    <View className="flex-row items-center justify-between px-4 pb-2 pt-3">
      <Text className="text-2xl font-bold text-ink" accessibilityRole="header">
        {title}
      </Text>
      {right}
    </View>
  ) : null;
  return (
    <SafeAreaView edges={edges} className="flex-1 bg-bg">
      {header}
      {scroll ? (
        <ScrollView
          contentContainerClassName="px-4 pb-32"
          keyboardShouldPersistTaps="handled"
          refreshControl={
            onRefresh ? (
              <RefreshControl
                refreshing={!!refreshing}
                onRefresh={onRefresh}
                tintColor={colors.accent}
                colors={[colors.accent]}
                progressBackgroundColor={colors.surface}
              />
            ) : undefined
          }>
          {children}
        </ScrollView>
      ) : (
        <View className="flex-1">{children}</View>
      )}
    </SafeAreaView>
  );
}
