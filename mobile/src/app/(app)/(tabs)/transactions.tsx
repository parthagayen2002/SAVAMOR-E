import { router } from 'expo-router';
import { ReceiptText, Search, X } from 'lucide-react-native';
import { useMemo, useState } from 'react';
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, SectionList, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import type { ExpenseFilters } from '@/api/endpoints';
import { useCategories, useDeleteExpense, useExpenseList, useRestoreExpense } from '@/api/queries';
import type { ExpenseKind } from '@/api/types';
import { TransactionRow } from '@/components/TransactionRow';
import { Chip } from '@/components/ui/primitives';
import { EmptyState, ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { formatDayHeader, toISODate } from '@/lib/dates';
import { groupByDay } from '@/lib/groupByDay';
import { formatINR } from '@/lib/money';
import { useDebounced } from '@/lib/useDebounced';
import { FONT } from '@/theme/fonts';
import { useTheme } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';

const KINDS: { value: ExpenseKind | null; label: string }[] = [
  { value: null, label: 'All' },
  { value: 'variable', label: 'Everyday' },
  { value: 'committed', label: 'Bills' },
  { value: 'one_off', label: 'One-off' },
];

export default function TransactionsScreen() {
  const { colors } = useTheme();
  const toast = useToast();
  const [query, setQuery] = useState('');
  const [kind, setKind] = useState<ExpenseKind | null>(null);
  const [categoryIds, setCategoryIds] = useState<string[]>([]);
  const q = useDebounced(query.trim(), 300);

  const filters: ExpenseFilters = useMemo(
    () => ({ q: q || undefined, kind: kind ?? undefined, category_id: categoryIds.length ? categoryIds : undefined }),
    [q, kind, categoryIds],
  );
  const list = useExpenseList(filters);
  const categories = useCategories();
  const remove = useDeleteExpense();
  const restore = useRestoreExpense();

  const items = useMemo(() => list.data?.pages.flatMap((p) => p.items) ?? [], [list.data]);
  const sections = useMemo(() => groupByDay(items), [items]);
  const today = toISODate(new Date());
  const filtered = !!(q || kind || categoryIds.length);

  const onDelete = (id: string, label: string) =>
    remove.mutate(id, {
      onSuccess: () =>
        toast({
          message: `Deleted ${label}`,
          actionLabel: 'Undo',
          onAction: () =>
            restore.mutate(id, { onError: (e) => toast({ message: errorMessage(e), tone: 'error' }) }),
        }),
      onError: (e) => toast({ message: errorMessage(e), tone: 'error' }),
    });

  const toggleCategory = (id: string) =>
    setCategoryIds((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]));

  return (
    <SafeAreaView edges={['top']} className="flex-1 bg-bg">
      <View className="px-4 pb-2 pt-3">
        <Text className="text-2xl font-bold text-ink" accessibilityRole="header">
          Transactions
        </Text>
        <View className="mt-3 min-h-[50px] flex-row items-center gap-2 rounded-xl border-3 border-outline bg-surface px-3">
          <Search size={18} color={colors.muted} />
          <TextInput
            value={query}
            onChangeText={setQuery}
            placeholder="Search merchant or note"
            placeholderTextColor={colors.faint}
            selectionColor={colors.accent}
            accessibilityLabel="Search transactions"
            returnKeyType="search"
            className="min-w-0 flex-1 text-base text-ink"
            style={{ fontFamily: FONT.medium, fontWeight: 'normal' }}
          />
          {query.length > 0 && (
            <Pressable onPress={() => setQuery('')} hitSlop={10} accessibilityLabel="Clear search">
              <X size={18} color={colors.muted} />
            </Pressable>
          )}
        </View>
      </View>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        // flex-none: on web the list below otherwise squeezes this row to a sliver.
        className="max-h-[56px] flex-none"
        contentContainerClassName="gap-2 px-4 pb-2">
        {KINDS.map((k) => (
          <Chip key={k.label} label={k.label} selected={kind === k.value} onPress={() => setKind(k.value)} />
        ))}
        <View className="mx-1 w-px bg-line" />
        {categories.data?.map((c) => (
          <Chip key={c.id} label={c.name} selected={categoryIds.includes(c.id)} onPress={() => toggleCategory(c.id)} />
        ))}
      </ScrollView>

      {list.isPending ? (
        <View className="gap-4 p-4">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <Skeleton key={i} height={48} />
          ))}
        </View>
      ) : list.error ? (
        <ErrorState error={list.error} onRetry={list.refetch} />
      ) : (
        <SectionList
          sections={sections}
          keyExtractor={(e) => e.id}
          stickySectionHeadersEnabled
          contentContainerClassName="pb-32"
          renderSectionHeader={({ section }) => (
            <View className="flex-row justify-between bg-bg px-4 pb-1 pt-4">
              <Text className="text-xs font-semibold uppercase tracking-widest text-muted">
                {formatDayHeader(section.day, today)}
              </Text>
              <Text className="text-xs font-semibold text-muted">{formatINR(section.total, { decimals: 0 })}</Text>
            </View>
          )}
          renderItem={({ item, index, section }) => (
            <TransactionRow
              index={section === sections[0] ? index : undefined}
              expense={item}
              onPress={() => router.push(`/expense/${item.id}`)}
              onDelete={() => onDelete(item.id, formatINR(item.amount_paise))}
            />
          )}
          onEndReachedThreshold={0.4}
          onEndReached={() => {
            if (list.hasNextPage && !list.isFetchingNextPage) list.fetchNextPage();
          }}
          ListFooterComponent={
            list.isFetchingNextPage ? <ActivityIndicator color={colors.accent} className="py-4" /> : undefined
          }
          ListEmptyComponent={
            filtered ? (
              <EmptyState title="No matches" body="Try a different search or clear the filters." />
            ) : (
              <EmptyState
                icon={<ReceiptText color={colors.accent} size={26} />}
                title="No expenses yet"
                body="Tap the + button to add your first one. It takes two taps."
              />
            )
          }
          refreshControl={
            <RefreshControl
              refreshing={list.isRefetching && !list.isFetchingNextPage}
              onRefresh={() => {
                list.refetch();
              }}
              tintColor={colors.accent}
              colors={[colors.accent]}
              progressBackgroundColor={colors.surface}
            />
          }
        />
      )}
    </SafeAreaView>
  );
}
