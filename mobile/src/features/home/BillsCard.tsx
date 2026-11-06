import { View } from 'react-native';

import { useMarkPaid } from '@/api/queries';
import type { Occurrence } from '@/api/types';
import { Button, Card } from '@/components/ui/primitives';
import { useToast } from '@/components/ui/Toast';
import { errorMessage } from '@/components/ui/states';
import { formatShortDate } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { Text } from '@/components/Text';

/** Overdue bills in red with "Mark paid" (D8), then the next few upcoming ones. */
export function BillsCard({ overdue, upcoming }: { overdue: Occurrence[]; upcoming: Occurrence[] }) {
  const toast = useToast();
  const markPaid = useMarkPaid();

  const pay = (bill: Occurrence) =>
    markPaid.mutate(bill, {
      onSuccess: () => toast({ message: `${bill.name} marked paid`, tone: 'success' }),
      onError: (e) => toast({ message: errorMessage(e), tone: 'error' }),
    });

  if (!overdue.length && !upcoming.length) return null;
  return (
    <Card className={`gap-1 py-2 ${upcoming.length ? '' : 'bg-danger-fill'}`}>
      {overdue.map((b, i) => (
        <View
          key={`${b.recurring_expense_id}-${b.due_date}`}
          className={`flex-row items-center gap-3 py-2.5 ${
            i < overdue.length - 1 || upcoming.length ? 'border-b-2 border-line' : ''
          }`}>
          <Text allowFontScaling={false} style={{ fontSize: 24, lineHeight: 30 }} accessibilityElementsHidden>
            ⏰
          </Text>
          <View className="flex-1">
            <Text className="text-base font-bold text-danger">{b.name} overdue</Text>
            <Text className="text-sm font-semibold text-ink">
              Since {formatShortDate(b.due_date)} · {formatINR(b.amount_paise, { decimals: 0 })}
            </Text>
          </View>
          <Button
            title="Mark paid"
            variant="danger"
            className="min-h-[44px] px-3"
            loading={markPaid.isPending && markPaid.variables === b}
            onPress={() => pay(b)}
          />
        </View>
      ))}
      {upcoming.slice(0, 4).map((b) => (
        <View key={`${b.recurring_expense_id}-${b.due_date}`} className="flex-row items-center gap-3 py-2.5">
          <View className="flex-1">
            <Text className="text-base font-semibold text-ink">{b.name}</Text>
            <Text className="text-sm text-muted">Due {formatShortDate(b.due_date)}</Text>
          </View>
          <Text className="text-base font-bold text-ink">{formatINR(b.amount_paise, { decimals: 0 })}</Text>
          <Button title="Paid" variant="secondary" className="min-h-[44px] px-3" onPress={() => pay(b)} />
        </View>
      ))}
    </Card>
  );
}
