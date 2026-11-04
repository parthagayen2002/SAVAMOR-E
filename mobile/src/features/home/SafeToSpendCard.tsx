import { ChevronRight, Info } from 'lucide-react-native';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import type { SafeToSpend } from '@/api/types';
import { Card } from '@/components/ui/primitives';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

/** The big number on Home (fixed for the day) + the smaller "left today" line (D8). */
export function SafeToSpendCard({ sts }: { sts: SafeToSpend }) {
  const { colors } = useTheme();
  const [open, setOpen] = useState(false);
  const overToday = sts.left_today_paise < 0;

  return (
    <Card className={sts.is_deficit ? 'border-danger/60' : ''}>
      <Text className="text-sm font-medium text-muted">Safe to spend today</Text>
      <Text
        className={`mt-1 text-5xl font-bold ${sts.is_deficit ? 'text-danger' : 'text-ink'}`}
        accessibilityLabel={`Safe to spend today ${formatINR(sts.daily_allowance_paise, { decimals: 0 })}`}>
        {formatINR(sts.daily_allowance_paise, { decimals: 0 })}
      </Text>
      <Text className={`mt-1 text-base font-medium ${overToday ? 'text-danger' : 'text-accent'}`}>
        {overToday
          ? `${formatINR(-sts.left_today_paise, { decimals: 0 })} over today's amount`
          : `${formatINR(sts.left_today_paise, { decimals: 0 })} left today`}
      </Text>

      {sts.is_deficit && (
        <Text className="mt-3 text-[15px] leading-5 text-danger">
          Your spending plus unpaid bills is {formatINR(sts.deficit_paise, { decimals: 0 })} over this
          cycle&apos;s budget.
        </Text>
      )}

      <Pressable
        onPress={() => setOpen((v) => !v)}
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        className="mt-3 min-h-[40px] flex-row items-center gap-1.5">
        <Info size={15} color={colors.muted} />
        <Text className="text-sm text-muted">Why this amount?</Text>
        <View style={{ transform: [{ rotate: open ? '90deg' : '0deg' }] }}>
          <ChevronRight size={15} color={colors.muted} />
        </View>
      </Pressable>
      {open && (
        <View className="mt-1 rounded-xl bg-raised p-3">
          <Line label="Monthly budget" value={formatINR(sts.budget_paise, { decimals: 0 })} />
          <Line label="− Spent before today" value={formatINR(sts.spent_before_today_paise, { decimals: 0 })} />
          <Line label="− Bills still to pay" value={formatINR(sts.bills_reserved_paise, { decimals: 0 })} />
          <Line label="÷ Days left (incl. today)" value={String(sts.days_left)} />
          <Text className="mt-2 text-xs leading-4 text-faint">
            This stays the same all day. Bills you pay today stay counted as reserved until midnight.
          </Text>
        </View>
      )}
    </Card>
  );
}

function Line({ label, value }: { label: string; value: string }) {
  return (
    <View className="flex-row justify-between py-1">
      <Text className="text-sm text-muted">{label}</Text>
      <Text className="text-sm font-medium text-ink">{value}</Text>
    </View>
  );
}
