/** New or edit trip: its name, where to, the dates, its own budget and any notes. */
import { DateTimePickerAndroid } from '@react-native-community/datetimepicker';
import { useState } from 'react';
import { Platform, View } from 'react-native';

import { ApiError } from '@/api/client';
import { useSaveTrip } from '@/api/queries';
import type { Trip } from '@/api/types';
import { Text } from '@/components/Text';
import { Button, Chip, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { formatShortDate, fromISODate, toISODate } from '@/lib/dates';
import { paiseToInput } from '@/lib/money';

import { InlineDatePicker } from './InlineDatePicker';
import { readTripForm, type TripFormErrors, type TripFormFields } from './present';

type Which = 'start' | 'end';

export function TripForm({ initial, onSaved }: { initial?: Trip; onSaved: (trip: Trip) => void }) {
  const save = useSaveTrip();
  const year = new Date().getFullYear();
  const [fields, setFields] = useState<TripFormFields>(() => {
    const today = toISODate(new Date());
    return {
      name: initial?.name ?? '',
      destination: initial?.destination ?? '',
      start: initial?.start_date ?? today,
      end: initial?.end_date ?? today,
      budget: initial ? paiseToInput(initial.budget_paise) : '',
      note: initial?.note ?? '',
    };
  });
  const [errors, setErrors] = useState<TripFormErrors>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [picking, setPicking] = useState<Which | null>(null);

  const update = (change: (f: TripFormFields) => TripFormFields) => {
    setFields(change);
    setErrors({});
    setFailure(null);
  };
  // Moving the start past the end moves the end with it, so the dates never cross.
  const setDay = (which: Which, day: string) =>
    update((f) => (which === 'start' ? { ...f, start: day, end: day > f.end ? day : f.end } : { ...f, end: day }));

  const pickDate = (which: Which) => {
    if (Platform.OS === 'android') {
      DateTimePickerAndroid.open({
        value: fromISODate(which === 'start' ? fields.start : fields.end),
        mode: 'date',
        minimumDate: which === 'end' ? fromISODate(fields.start) : undefined,
        onChange: (event, date) => {
          if (event.type === 'set' && date) setDay(which, toISODate(date));
        },
      });
    } else {
      setPicking((open) => (open === which ? null : which));
    }
  };

  const submit = () => {
    const { body, errors: found } = readTripForm(fields);
    if (!body) return setErrors(found);
    save.mutate(
      { id: initial?.id, body },
      {
        onSuccess: onSaved,
        onError: (err) =>
          err instanceof ApiError && err.code === 'end_before_start'
            ? setErrors({ dates: err.friendly })
            : setFailure(errorMessage(err)),
      },
    );
  };

  return (
    <View>
      <TextField
        label="Trip name"
        value={fields.name}
        onChangeText={(name) => update((f) => ({ ...f, name }))}
        placeholder="e.g. Goa with friends"
        maxLength={60}
        autoFocus={!initial}
        error={errors.name}
      />
      <TextField
        label="Where to (optional)"
        value={fields.destination}
        onChangeText={(destination) => update((f) => ({ ...f, destination }))}
        placeholder="e.g. North Goa"
        maxLength={60}
      />

      <Text className="mb-2 text-sm font-medium text-muted">Dates</Text>
      <View className="mb-4">
        {/* "From 2 Nov" / "To 6 Nov": each chip says which date it is, to the eye and to screen readers. */}
        <View className="flex-row flex-wrap gap-2">
          <Chip
            label={`From ${formatShortDate(fields.start, year)}`}
            selected={picking === 'start'}
            onPress={() => pickDate('start')}
          />
          <Chip
            label={`To ${formatShortDate(fields.end, year)}`}
            selected={picking === 'end'}
            onPress={() => pickDate('end')}
          />
        </View>
        {errors.dates && <Text className="mt-1 text-sm font-semibold text-danger">{errors.dates}</Text>}
      </View>
      {picking && (
        <InlineDatePicker
          key={picking}
          value={picking === 'start' ? fields.start : fields.end}
          label={picking === 'start' ? 'Start date' : 'End date'}
          min={picking === 'end' ? fields.start : undefined}
          onPick={(day) => {
            setPicking(null);
            if (day) setDay(picking, day);
          }}
        />
      )}

      <TextField
        label="Trip budget"
        big
        prefix="₹"
        value={fields.budget}
        onChangeText={(budget) => update((f) => ({ ...f, budget }))}
        placeholder="8,000"
        keyboardType="decimal-pad"
        error={errors.budget}
        hint="Kept apart from your monthly budget."
      />
      <TextField
        label="Notes (optional)"
        value={fields.note}
        onChangeText={(note) => update((f) => ({ ...f, note }))}
        placeholder="Booking numbers, who's coming, anything"
        multiline
        maxLength={500}
      />

      {failure && (
        <Text accessibilityRole="alert" className="mb-3 text-[15px] text-danger">
          {failure}
        </Text>
      )}
      <Button title={initial ? 'Save changes' : 'Save trip'} loading={save.isPending} onPress={submit} className="mt-4" />
    </View>
  );
}
