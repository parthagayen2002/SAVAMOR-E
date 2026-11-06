import DateTimePicker, { DateTimePickerAndroid } from '@react-native-community/datetimepicker';
import * as Haptics from 'expo-haptics';
import { ChevronRight } from 'lucide-react-native';
import { useMemo, useRef, useState } from 'react';
import { Platform, View } from 'react-native';

import { useCategories, useDashboard } from '@/api/queries';
import type { Category, Expense, ExpenseCreate, ExpenseKind } from '@/api/types';
import { Art } from '@/components/Art';
import { Pop, PressableScale, Swing } from '@/components/motion';
import { Button, Chip, Segmented, Sticker, TextField, type TextInputRef } from '@/components/ui/primitives';
import { addDays, formatShortDate, fromISODate, toISODate } from '@/lib/dates';
import { paiseToInput, parseRupees } from '@/lib/money';
import { categoryVisual } from '@/lib/visuals';
import { useTheme } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';

export type EditorValue = ExpenseCreate;

type Props = {
  mode: 'quick' | 'edit';
  initial?: Expense;
  saving: boolean;
  onSubmit: (value: EditorValue) => void;
  onDelete?: () => void;
};

/** Categories the user spends on most come first, so the usual one is under the thumb. */
function useOrderedCategories(): Category[] {
  const categories = useCategories();
  const dashboard = useDashboard();
  return useMemo(() => {
    const counts = new Map(dashboard.data?.category_breakdown.map((c) => [c.category_id, c.count]) ?? []);
    return [...(categories.data ?? [])].sort((a, b) => (counts.get(b.id) ?? 0) - (counts.get(a.id) ?? 0));
  }, [categories.data, dashboard.data]);
}

export function ExpenseEditor({ mode, initial, saving, onSubmit, onDelete }: Props) {
  const { colors } = useTheme();
  const categories = useOrderedCategories();
  const today = toISODate(new Date());
  const amountRef = useRef<TextInputRef>(null);

  const [amount, setAmount] = useState(initial ? paiseToInput(initial.amount_paise) : '');
  const [categoryId, setCategoryId] = useState<string | null>(initial?.category_id ?? null);
  const [showDetails, setShowDetails] = useState(mode === 'edit');
  const [note, setNote] = useState(initial?.note ?? '');
  const [merchant, setMerchant] = useState(initial?.merchant ?? '');
  const [tags, setTags] = useState(initial?.tags.join(', ') ?? '');
  const [kind, setKind] = useState<ExpenseKind>(initial?.kind ?? 'variable');
  const [day, setDay] = useState(initial?.local_date ?? today);
  const [dayChanged, setDayChanged] = useState(false);
  const [showIosPicker, setShowIosPicker] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const kindLocked = !!initial?.recurring_expense_id; // a paid bill stays "committed"

  const build = (category: string | null): EditorValue | null => {
    const paise = parseRupees(amount);
    if (paise === null) {
      setError('Enter an amount like 180 or 180.50');
      amountRef.current?.focus();
      return null;
    }
    if (!category) {
      setError('Pick a category');
      return null;
    }
    setError(null);
    const value: EditorValue = {
      amount_paise: paise,
      category_id: category,
      note: note.trim() || null,
      merchant: merchant.trim() || null,
      tags: tags.split(',').map((t) => t.trim().toLowerCase()).filter(Boolean).slice(0, 10),
      kind: kindLocked ? 'committed' : kind,
    };
    // Only send a date when the user picked one; otherwise the server uses "now".
    if (mode === 'quick' ? day !== today : dayChanged) value.spent_on = day;
    return value;
  };

  const submit = (category = categoryId) => {
    const value = build(category);
    if (value) {
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => undefined);
      onSubmit(value);
    }
  };

  const onCategory = (id: string) => {
    setCategoryId(id);
    if (mode === 'quick' && !showDetails) submit(id); // quick add: tapping a category saves
  };

  const pickDate = () => {
    const current = fromISODate(day);
    if (Platform.OS === 'android') {
      DateTimePickerAndroid.open({
        value: current,
        mode: 'date',
        maximumDate: new Date(),
        onChange: (event, date) => {
          if (event.type === 'set' && date) {
            setDay(toISODate(date));
            setDayChanged(true);
          }
        },
      });
    } else {
      setShowIosPicker(true);
    }
  };

  return (
    <View>
      <TextField
        ref={amountRef}
        big
        prefix="₹"
        value={amount}
        onChangeText={(t) => {
          setAmount(t);
          if (error) setError(null);
        }}
        placeholder="0"
        keyboardType="decimal-pad"
        autoFocus={mode === 'quick'}
        accessibilityLabel="Amount in rupees"
        error={error}
      />

      <Text className="mb-2 text-sm font-medium text-muted">
        {mode === 'quick' && !showDetails ? 'Tap a category to save' : 'Category'}
      </Text>
      {/* Big picture tiles, 3 per row: easy one-handed targets; in quick mode a tap saves. */}
      <View className="flex-row flex-wrap gap-2">
        {categories.map((c) => {
          const selected = categoryId === c.id;
          return (
            <Sticker
              key={c.id}
              containerStyle={{ width: '31.5%' }}
              accessibilityRole="button"
              accessibilityState={{ selected }}
              accessibilityLabel={c.name}
              onPress={() => onCategory(c.id)}
              className={`min-h-[88px] items-center justify-center gap-1.5 rounded-2xl border-3 border-outline px-1 py-2.5 ${
                selected ? 'bg-mint' : 'bg-surface'
              }`}>
              <Pop trigger={selected} only={selected} wiggle>
                <Art visual={categoryVisual(c.name, c.icon)} size={40} />
              </Pop>
              <Text
                className={`text-center text-xs font-bold ${selected ? 'text-on-accent' : 'text-ink'}`}
                numberOfLines={2}>
                {c.name}
              </Text>
            </Sticker>
          );
        })}
      </View>

      {mode === 'quick' && (
        <PressableScale scaleTo={0.96}
          onPress={() => setShowDetails((v) => !v)}
          accessibilityRole="button"
          accessibilityState={{ expanded: showDetails }}
          className="mt-4 min-h-[44px] flex-row items-center gap-1">
          <Text className="text-[15px] font-bold text-accent">{showDetails ? 'Fewer details' : 'Add details (date, note, tags)'}</Text>
          <Swing open={showDetails}>
            <ChevronRight size={16} color={colors.accent} />
          </Swing>
        </PressableScale>
      )}

      {showDetails && (
        <View className="mt-4">
          <Text className="mb-2 text-sm font-medium text-muted">Date</Text>
          <View className="mb-4 flex-row flex-wrap gap-2">
            <Chip label="Today" selected={day === today} onPress={() => { setDay(today); setDayChanged(true); }} />
            <Chip
              label="Yesterday"
              selected={day === addDays(today, -1)}
              onPress={() => { setDay(addDays(today, -1)); setDayChanged(true); }}
            />
            <Chip
              label={day !== today && day !== addDays(today, -1) ? formatShortDate(day) : 'Pick date…'}
              selected={day !== today && day !== addDays(today, -1)}
              onPress={pickDate}
            />
          </View>
          {showIosPicker && (
            <DateTimePicker
              value={fromISODate(day)}
              mode="date"
              display="inline"
              maximumDate={new Date()}
              onChange={(_, date) => {
                setShowIosPicker(false);
                if (date) {
                  setDay(toISODate(date));
                  setDayChanged(true);
                }
              }}
            />
          )}
          <TextField label="Note" value={note} onChangeText={setNote} placeholder="e.g. lunch with friends" maxLength={500} />
          <TextField label="Merchant" value={merchant} onChangeText={setMerchant} placeholder="e.g. Swiggy" maxLength={100} />
          <TextField
            label="Tags"
            value={tags}
            onChangeText={setTags}
            placeholder="delivery, work"
            autoCapitalize="none"
            hint="Separate with commas"
          />
          {kindLocked ? (
            <Text className="mb-4 text-sm text-muted">This is a paid bill, so it stays a bill.</Text>
          ) : (
            <View className="mb-4">
              <Text className="mb-2 text-sm font-medium text-muted">Type</Text>
              <Segmented
                value={kind}
                onChange={setKind}
                options={[
                  { value: 'variable', label: 'Everyday' },
                  { value: 'one_off', label: 'One-off big buy' },
                  { value: 'committed', label: 'Bill' },
                ]}
              />
              <Text className="mt-1.5 text-xs text-faint">
                One-off purchases count toward your budget but don&apos;t skew your daily average.
              </Text>
            </View>
          )}
        </View>
      )}

      {(mode === 'edit' || showDetails) && (
        <Button title={mode === 'edit' ? 'Save changes' : 'Save expense'} loading={saving} onPress={() => submit()} className="mt-4" />
      )}
      {onDelete && <Button title="Delete expense" variant="danger" className="mt-3" onPress={onDelete} />}
    </View>
  );
}
