import { TriangleAlert } from 'lucide-react-native';
import { Text, View } from 'react-native';

import { useMarkPaid } from '@/api/queries';
import type { Occurrence } from '@/api/types';
import { Button, Card } from '@/components/ui/primitives';
import { useToast } from '@/components/ui/Toast';
import { errorMessage } from '@/components/ui/states';
import { formatShortDate } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

/** Overdue bills in red with "Mark paid" (D8), then the next few upcoming ones. */
export function BillsCard({ overdue, upcoming }: { overdue: Occurrence[]; upcoming: Occurrence[] }) {
  const { colors } = useTheme();
  const toast = useToast();
  const markPaid = useMarkPaid();

  const pay = (bill: Occurrence) =>
    markPaid.mutate(bill, {
      onSuccess: () => toast({ message: `${bill.name} marked paid`, tone: 'success' }),
      onError: (e) => toast({ message: errorMessage(e), tone: 'error' }),
    });

  if (!overdue.length && !upcoming.length) return null;
  return (
    <Card className="gap-1">
      {overdue.map((b) => (
        <View
          key={`${b.recurring_expense_id}-${b.due_date}`}
          className="flex-row items-center gap-3 border-b border-line py-2.5">
          <TriangleAlert size={20} color={colors.danger} />
          <View className="flex-1">
            <Text className="text-base font-medium text-danger">{b.name}</Text>
            <Text className="text-sm text-danger/80">
              Overdue since {formatShortDate(b.due_date)} · {formatINR(b.amount_paise, { decimals: 0 })}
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
            <Text className="text-base text-ink">{b.name}</Text>
            <Text className="text-sm text-muted">Due {formatShortDate(b.due_date)}</Text>
          </View>
          <Text className="text-base font-medium text-ink">{formatINR(b.amount_paise, { decimals: 0 })}</Text>
          <Button title="Paid" variant="secondary" className="min-h-[44px] px-3" onPress={() => pay(b)} />
        </View>
      ))}
    </Card>
  );
}
