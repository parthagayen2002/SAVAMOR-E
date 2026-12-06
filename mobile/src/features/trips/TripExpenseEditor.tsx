/** Add or edit a trip expense: the amount, what it was for, the day it was paid and a note. */
import { DateTimePickerAndroid } from '@react-native-community/datetimepicker';
import * as Haptics from 'expo-haptics';
import { router } from 'expo-router';
import { useRef, useState } from 'react';
import { Platform, View } from 'react-native';

import { ApiError } from '@/api/client';
import { useDeleteTripExpense, useRestoreTripExpense, useSaveTripExpense, useTripKinds } from '@/api/queries';
import type { TripExpense } from '@/api/types';
import { Text } from '@/components/Text';
import { Button, Chip, TextField, type TextInputRef } from '@/components/ui/primitives';
import { ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { addDays, formatShortDate, fromISODate, toISODate } from '@/lib/dates';
import { formatINR, paiseToInput, parseRupees } from '@/lib/money';

import { InlineDatePicker } from './InlineDatePicker';
import { KindPicker } from './KindPicker';
import type { BuiltInKind, KindChoice } from './present';

type Errors = { amount?: string; kind?: string; day?: string };

export function TripExpenseEditor({ tripId, initial }: { tripId: string; initial?: TripExpense }) {
  const kinds = useTripKinds();
  const save = useSaveTripExpense();
  const remove = useDeleteTripExpense();
  const restore = useRestoreTripExpense();
  const toast = useToast();
  const today = toISODate(new Date());
  const yesterday = addDays(today, -1);
  const amountRef = useRef<TextInputRef>(null);

  const [amount, setAmount] = useState(initial ? paiseToInput(initial.amount_paise) : '');
  const [choice, setChoice] = useState<KindChoice | null>(
    initial ? { kind: initial.kind as BuiltInKind, custom_kind_id: initial.custom_kind_id } : null,
  );
  const [day, setDay] = useState(initial?.day ?? today);
  const [dayChanged, setDayChanged] = useState(false);
  const [note, setNote] = useState(initial?.note ?? '');
  const [showPicker, setShowPicker] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [failure, setFailure] = useState<string | null>(null);

  const chooseDay = (d: string) => {
    setDay(d);
    setDayChanged(true);
    setErrors((e) => ({ ...e, day: undefined }));
  };

  const pickDate = () => {
    if (Platform.OS === 'android') {
      DateTimePickerAndroid.open({
        value: fromISODate(day),
        mode: 'date',
        maximumDate: new Date(),
        onChange: (event, date) => {
          if (event.type === 'set' && date) chooseDay(toISODate(date));
        },
      });
    } else {
      setShowPicker(true);
    }
  };

  const submit = () => {
    const paise = parseRupees(amount);
    if (paise === null || !choice) {
      setErrors({
        amount: paise === null ? 'Enter an amount like 180 or 180.50' : undefined,
        kind: choice ? undefined : 'Pick what it was for',
      });
      if (paise === null) amountRef.current?.focus();
      return;
    }
    setErrors({});
    setFailure(null);
    const body = {
      amount_paise: paise,
      kind: choice.kind,
      custom_kind_id: choice.custom_kind_id,
      note: note.trim() || null,
      // Only send a day when the user picked one; otherwise the server uses today.
      ...((initial ? dayChanged : day !== today) ? { day } : {}),
    };
    Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => undefined);
    save.mutate(
      { tripId, id: initial?.id, body },
      {
        onSuccess: (e) => {
          toast({ message: initial ? 'Saved' : `Saved ${formatINR(e.amount_paise)} · ${e.kind_name}`, tone: 'success' });
          router.back();
        },
        onError: (err) =>
          err instanceof ApiError && err.code === 'future_date'
            ? setErrors({ day: err.friendly })
            : setFailure(errorMessage(err)),
      },
    );
  };

  const onDelete = (e: TripExpense) =>
    remove.mutate(
      { tripId, id: e.id },
      {
        onSuccess: () => {
          toast({
            message: `Deleted ${formatINR(e.amount_paise)}`,
            actionLabel: 'Undo',
            onAction: () =>
              restore.mutate(
                { tripId, id: e.id },
                { onError: (err) => toast({ message: errorMessage(err), tone: 'error' }) },
              ),
          });
          router.back();
        },
        onError: (err) => toast({ message: errorMessage(err), tone: 'error' }),
      },
    );

  const picked = day !== today && day !== yesterday;

  return (
    <View>
      <TextField
        ref={amountRef}
        big
        prefix="₹"
        value={amount}
        onChangeText={(t) => {
          setAmount(t);
          setErrors((e) => ({ ...e, amount: undefined }));
        }}
        placeholder="0"
        keyboardType="decimal-pad"
        autoFocus={!initial}
        accessibilityLabel="Amount in rupees"
        error={errors.amount}
      />

      <Text className="mb-2 text-sm font-medium text-muted">What was it for?</Text>
      {kinds.isPending ? (
        <View className="flex-row gap-2">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} height={88} width="31.5%" className="rounded-2xl" />
          ))}
        </View>
      ) : kinds.error ? (
        <ErrorState error={kinds.error} onRetry={kinds.refetch} />
      ) : (
        <KindPicker
          kinds={kinds.data}
          selected={choice}
          onSelect={(c) => {
            setChoice(c);
            setErrors((e) => ({ ...e, kind: undefined }));
          }}
        />
      )}
      {errors.kind && <Text className="mt-1 text-sm font-semibold text-danger">{errors.kind}</Text>}

      <Text className="mb-2 mt-4 text-sm font-medium text-muted">Day paid</Text>
      <View className="mb-4">
        <View className="flex-row flex-wrap gap-2">
          <Chip label="Today" selected={day === today} onPress={() => chooseDay(today)} />
          <Chip label="Yesterday" selected={day === yesterday} onPress={() => chooseDay(yesterday)} />
          <Chip label={picked ? formatShortDate(day) : 'Pick date…'} selected={picked} onPress={pickDate} />
        </View>
        {errors.day && <Text className="mt-1 text-sm font-semibold text-danger">{errors.day}</Text>}
      </View>
      {showPicker && (
        <InlineDatePicker
          value={day}
          label="Day paid"
          max={today}
          onPick={(d) => {
            setShowPicker(false);
            if (d) chooseDay(d);
          }}
        />
      )}

      <TextField
        label="Note (optional)"
        value={note}
        onChangeText={setNote}
        placeholder="e.g. Mumbai to Goa, sleeper"
        maxLength={100}
      />

      {failure && (
        <Text accessibilityRole="alert" className="mb-3 text-[15px] text-danger">
          {failure}
        </Text>
      )}
      <Button title={initial ? 'Save changes' : 'Save expense'} loading={save.isPending} onPress={submit} className="mt-4" />
      {initial && (
        <Button
          title="Delete expense"
          variant="danger"
          className="mt-3"
          disabled={remove.isPending}
          onPress={() => onDelete(initial)}
        />
      )}
    </View>
  );
}
