import { router } from 'expo-router';
import { X } from 'lucide-react-native';
import { Modal, Pressable, ScrollView, View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { Insight } from '@/api/types';
import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { TransactionRow } from '@/components/TransactionRow';
import { useTheme } from '@/theme/ThemeProvider';

import { sourcesNote } from './present';

/** Bottom sheet: the facts behind an insight and the exact expenses it was built from. */
export function WhySheet({ insight, onClose }: { insight: Insight | null; onClose: () => void }) {
  const { colors, shadow, themeVars } = useTheme();
  const insets = useSafeAreaInsets();
  const note = insight ? sourcesNote(insight) : null;

  return (
    <Modal visible={!!insight} transparent animationType="slide" onRequestClose={onClose}>
      {/* Swipeable rows need their own gesture root inside a modal on Android. */}
      <GestureHandlerRootView style={[{ flex: 1 }, themeVars]}>
        <Pressable className="flex-1 bg-black/40" onPress={onClose} accessibilityLabel="Close" />
        {insight && (
          <View
            className="max-h-[78%] rounded-t-3xl border-3 border-b-0 border-outline bg-bg"
            style={[shadow.card, { paddingBottom: Math.max(insets.bottom, 16) }]}>
            <View className="flex-row items-start gap-3 px-4 pb-2 pt-4">
              <View className="flex-1">
                <Text className="text-xs font-bold uppercase tracking-widest text-muted">Why?</Text>
                <Text className="mt-1 text-lg font-bold text-ink">{insight.title}</Text>
              </View>
              <PressableScale
                onPress={onClose}
                scaleTo={0.85}
                accessibilityRole="button"
                accessibilityLabel="Close"
                className="h-10 w-10 items-center justify-center rounded-full border-2 border-outline bg-surface">
                <X size={18} color={colors.ink} strokeWidth={2.6} />
              </PressableScale>
            </View>
            <ScrollView contentContainerClassName="px-4 pb-4">
              <View className="mb-3 rounded-2xl border-2 border-outline bg-surface p-3">
                <Text className="text-xs font-bold text-muted">The numbers used</Text>
                {Object.entries(insight.facts)
                  .filter(([k]) => k !== 'basis')
                  .map(([k, v]) => (
                    <View key={k} className="mt-1 flex-row justify-between gap-3">
                      <Text className="text-sm text-muted">{k.replace(/_/g, ' ')}</Text>
                      <Text className="flex-shrink text-right text-sm font-bold text-ink">{v}</Text>
                    </View>
                  ))}
              </View>
              <Text className="mb-1 text-xs font-bold uppercase tracking-widest text-muted">{insight.sources_label}</Text>
              {note && <Text className="mb-1 text-xs text-faint">{note}</Text>}
              {insight.sources.length === 0 ? (
                <Text className="py-3 text-sm text-muted">No expenses yet this cycle.</Text>
              ) : (
                insight.sources.map((e) => (
                  <TransactionRow
                    key={e.id}
                    expense={e}
                    onPress={() => {
                      onClose();
                      router.push(`/expense/${e.id}`);
                    }}
                  />
                ))
              )}
            </ScrollView>
          </View>
        )}
      </GestureHandlerRootView>
    </Modal>
  );
}
