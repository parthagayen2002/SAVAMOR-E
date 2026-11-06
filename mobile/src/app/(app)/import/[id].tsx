import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useConfirmImport, useImport, usePatchImportRow } from '@/api/queries';
import type { ImportRow } from '@/api/types';
import { PressableScale, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Badge, Button, Card } from '@/components/ui/primitives';
import { ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { AmountInput } from '@/features/expense/TypeItPanel';
import { CategoryPicker } from '@/features/imports/CategoryPicker';
import { batchTitle, categoryHint, confirmLabel, rowSections, rowTitle } from '@/features/imports/present';
import { formatDayHeader, toISODate } from '@/lib/dates';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

/** Review parsed SMS / statement rows: fix, skip or force a row, then import the ready ones. */
export default function ImportReviewScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const batch = useImport(id);
  const patch = usePatchImportRow(id);
  const confirm = useConfirmImport(id);
  const toast = useToast();
  const insets = useSafeAreaInsets();
  const { shadow } = useTheme();

  if (batch.isPending) {
    return (
      <View className="flex-1 gap-3 bg-bg p-4">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} height={120} className="rounded-2xl" />
        ))}
      </View>
    );
  }
  if (batch.error) {
    return (
      <View className="flex-1 bg-bg p-4">
        <ErrorState error={batch.error} onRetry={batch.refetch} />
      </View>
    );
  }
  const b = batch.data;
  const edit = (row: ImportRow, change: Parameters<typeof patch.mutate>[0]['patch']) =>
    patch.mutate({ rowId: row.id, patch: change }, { onError: (e) => toast({ message: errorMessage(e), tone: 'error' }) });

  return (
    <View className="flex-1 bg-bg">
      <ScrollView contentContainerClassName="p-4 pb-40">
        <Text className="text-2xl font-bold text-ink">{batchTitle(b)}</Text>
        <Text className="mb-2 text-sm text-muted">
          {b.rows.length} {b.rows.length === 1 ? 'row' : 'rows'} read · nothing is saved until you import
        </Text>
        {rowSections(b).map((section) => (
          <View key={section.key} className="mt-4 gap-2.5">
            <Text className="text-xs font-bold uppercase tracking-widest text-muted">
              {section.title} · {section.rows.length}
            </Text>
            {section.hint && <Text className="-mt-1 text-xs text-faint">{section.hint}</Text>}
            {section.rows.map((row, i) => (
              <Reveal key={row.id} order={i}>
                <RowCard row={row} onEdit={(change) => edit(row, change)} busy={patch.isPending} />
              </Reveal>
            ))}
          </View>
        ))}
      </ScrollView>

      <View
        className="absolute bottom-0 left-0 right-0 border-t-3 border-outline bg-surface px-4 pt-3"
        style={[shadow.card, { paddingBottom: Math.max(insets.bottom, 12) }]}>
        <Button
          title={confirmLabel(b)}
          disabled={(b.counts.ready ?? 0) === 0}
          loading={confirm.isPending}
          onPress={() =>
            confirm.mutate(undefined, {
              onSuccess: (r) => {
                toast({ message: `Imported ${r.imported} ${r.imported === 1 ? 'expense' : 'expenses'}`, tone: 'success' });
                router.back();
              },
              onError: (e) => toast({ message: errorMessage(e), tone: 'error' }),
            })
          }
        />
      </View>
    </View>
  );
}

function RowCard({
  row,
  onEdit,
  busy,
}: {
  row: ImportRow;
  onEdit: (change: { amount_paise?: number; category_id?: string; status?: 'ready' | 'skipped' }) => void;
  busy: boolean;
}) {
  const [showRaw, setShowRaw] = useState(false);
  const [amount, setAmount] = useState<number | null>(null); // typed, saved with "Use"
  const today = toISODate(new Date());
  const debitLike = row.kind === 'debit' || row.status === 'ready';
  const muted = row.status === 'skipped';
  const badge = {
    ready: <Badge label="Ready" tone="ok" />,
    needs_review: <Badge label="Needs a look" tone="warn" />,
    duplicate: <Badge label="Duplicate?" tone="warn" />,
    imported: <Badge label="Imported ✓" tone="ok" />,
    skipped: <Badge label={row.kind === 'credit' ? 'Money in' : 'Skipped'} />,
  }[row.status];

  return (
    <Card flat className={`gap-2 ${muted ? 'opacity-80' : ''}`}>
      <View className="flex-row items-start gap-2">
        <View className="flex-1">
          {badge}
          <Text className="mt-1 text-[16px] font-bold text-ink" numberOfLines={2}>
            {rowTitle(row)}
          </Text>
          {row.spent_on && (
            <Text className="text-xs text-muted">
              {formatDayHeader(row.spent_on, today)}
              {row.account ? ` · a/c ••${row.account}` : ''}
            </Text>
          )}
        </View>
        {row.amount_paise !== null && (
          <Text className={`text-lg font-bold ${muted ? 'text-muted' : 'text-ink'}`}>{formatINR(row.amount_paise)}</Text>
        )}
      </View>

      {row.status === 'needs_review' && (
        <View className="flex-row items-center gap-2">
          <View className="flex-1 flex-row items-center gap-2 rounded-xl border-2 border-dashed border-outline px-3">
            <Text className="text-2xl font-bold text-muted">₹</Text>
            <AmountInput paise={row.amount_paise} label={`Amount for ${rowTitle(row)}`} onChange={setAmount} />
          </View>
          <Button
            title="Use"
            disabled={amount === null || busy}
            onPress={() => amount !== null && onEdit({ amount_paise: amount })}
          />
        </View>
      )}

      {debitLike && row.status !== 'imported' && (
        <CategoryPicker
          value={row.category_id}
          name={row.category_name}
          hint={categoryHint(row.category_source)}
          onChange={(category_id) => onEdit({ category_id })}
          disabled={busy}
        />
      )}

      {row.explanation && <Text className="text-xs leading-4 text-muted">{row.explanation}</Text>}

      <View className="flex-row flex-wrap items-center gap-2">
        {row.status === 'ready' && <Button variant="ghost" title="Skip" onPress={() => onEdit({ status: 'skipped' })} />}
        {(row.status === 'duplicate' || (row.status === 'skipped' && row.amount_paise !== null)) && (
          <Button variant="secondary" title="Import anyway" onPress={() => onEdit({ status: 'ready' })} />
        )}
        <PressableScale onPress={() => setShowRaw((v) => !v)} scaleTo={0.95} accessibilityRole="button" className="min-h-[40px] justify-center px-1">
          <Text className="text-sm font-bold text-accent">{showRaw ? 'Hide message' : 'Show message'}</Text>
        </PressableScale>
      </View>
      {showRaw && (
        <Text className="rounded-xl bg-raised p-2 text-xs leading-4 text-ink" selectable>
          {row.raw_text}
        </Text>
      )}
    </Card>
  );
}
