/** The calendar shown under the date chips where the phone has no date dialog (iOS; Android
 *  opens DateTimePickerAndroid instead). InlineDatePicker.web.tsx is the browser's date input. */
import DateTimePicker from '@react-native-community/datetimepicker';

import { fromISODate, toISODate } from '@/lib/dates';

export type InlineDatePickerProps = {
  value: string;
  label: string;
  min?: string;
  max?: string;
  /** The picked day (YYYY-MM-DD), or null when nothing was picked. */
  onPick: (day: string | null) => void;
};

export function InlineDatePicker({ value, label, min, max, onPick }: InlineDatePickerProps) {
  return (
    <DateTimePicker
      value={fromISODate(value)}
      mode="date"
      display="inline"
      accessibilityLabel={label}
      minimumDate={min ? fromISODate(min) : undefined}
      maximumDate={max ? fromISODate(max) : undefined}
      onChange={(_, date) => onPick(date ? toISODate(date) : null)}
    />
  );
}
