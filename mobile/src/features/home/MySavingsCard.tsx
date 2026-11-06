import { router } from 'expo-router';
import { ChevronRight } from 'lucide-react-native';
import { View } from 'react-native';

import { useCommitments, useSavings } from '@/api/queries';
import { Sticker } from '@/components/ui/primitives';
import { Text } from '@/components/Text';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

const rupees = (p: number) => formatINR(p, { decimals: 0 });

/** Home's way into "My savings": total put in, this month, cover. Loads on its own. */
export function MySavingsCard() {
  const { colors } = useTheme();
  const savings = useSavings();
  const commitments = useCommitments();
  const t = savings.data?.totals;
  const cover = commitments.data?.totals.cover_paise ?? 0;
  const empty = savings.data !== undefined && savings.data.plans.length === 0;

  return (
    <Sticker
      onPress={() => router.push('/savings')}
      accessibilityRole="button"
      accessibilityLabel={t && !empty ? `My savings: ${rupees(t.put_in_paise)} put in. Open` : 'My savings. Open'}
      className="rounded-3xl border-3 border-outline bg-surface p-4">
      <View className="flex-row items-center gap-3">
        <Text allowFontScaling={false} style={{ fontSize: 34 }} accessibilityElementsHidden>
          🐷
        </Text>
        <View className="flex-1">
          <Text className="text-sm font-semibold text-muted">My savings</Text>
          {t && !empty ? (
            <>
              <Text className="text-2xl font-bold text-ink">{rupees(t.put_in_paise)}</Text>
              <Text className="text-sm text-muted">
                This month +{rupees(t.this_cycle_paise)}
                {cover > 0 ? ` · 🛡️ ${rupees(cover)} cover` : ''}
              </Text>
            </>
          ) : (
            <Text className="text-[15px] leading-5 text-ink">
              {savings.isPending ? '…' : 'Track stocks, SIPs, LIC, FD, PPF and gold in one place'}
            </Text>
          )}
        </View>
        <ChevronRight size={20} color={colors.faint} />
      </View>
    </Sticker>
  );
}
