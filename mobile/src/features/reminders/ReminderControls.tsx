import { Switch, View } from 'react-native';

import { Text } from '@/components/Text';
import { Card, Chip } from '@/components/ui/primitives';
import { useToast } from '@/components/ui/Toast';
import { useTheme } from '@/theme/ThemeProvider';

import { MORNING_HOURS, REMINDER_HOURS, hourLabel, type ReminderSettings } from './plan';
import { ensurePermission, remindersSupported } from './scheduler';
import { useReminderSettings } from './useReminders';

/** One switch. Turning it on asks for notification permission first. */
export function ReminderSwitch({
  which,
  title,
  subtitle,
}: {
  which: keyof Pick<ReminderSettings, 'bills' | 'wishlist' | 'morning'>;
  title: string;
  subtitle: string;
}) {
  const { colors } = useTheme();
  const toast = useToast();
  const [settings, update] = useReminderSettings();
  const on = settings[which];

  const toggle = async (next: boolean) => {
    if (next && !(await ensurePermission())) {
      toast({ message: 'Allow notifications for Expo Go / Savamore in your phone settings first.', tone: 'error' });
      return;
    }
    update({ [which]: next });
    if (next) toast({ message: 'Reminders on', tone: 'success' });
  };

  return (
    <View className="min-h-[60px] flex-row items-center gap-3 py-2">
      <View className="flex-1">
        <Text className="text-base font-semibold text-ink">{title}</Text>
        <Text className="text-sm leading-5 text-muted">
          {subtitle}
          {remindersSupported ? '' : ' (phone app only)'}
        </Text>
      </View>
      <Switch
        value={on}
        onValueChange={toggle}
        disabled={!remindersSupported}
        accessibilityLabel={title}
        trackColor={{ false: colors.line, true: colors.mint }}
        thumbColor={on ? colors.outline : colors.surface}
        ios_backgroundColor={colors.line}
      />
    </View>
  );
}

/** Settings → Reminders: both switches and the time bill reminders arrive. */
export function ReminderSettingsCard() {
  const [settings, update] = useReminderSettings();
  return (
    <Card className="gap-1">
      {!remindersSupported && (
        <Text className="mb-2 text-sm leading-5 text-warn">Reminders work in the phone app only, not in the browser.</Text>
      )}
      <ReminderSwitch
        which="morning"
        title="Morning summary"
        subtitle="What's safe to spend today, bills due and wishlist items ready."
      />
      {settings.morning && (
        <View className="mb-2 flex-row flex-wrap gap-2">
          {MORNING_HOURS.map((h) => (
            <Chip key={h} label={hourLabel(h)} selected={settings.morningHour === h} onPress={() => update({ morningHour: h })} />
          ))}
        </View>
      )}
      <ReminderSwitch which="bills" title="Bills" subtitle="The day before each unpaid bill is due." />
      <ReminderSwitch which="wishlist" title="Wishlist" subtitle="When an item's wait is over." />
      <Text className="mb-2 mt-3 text-sm font-semibold text-muted">Bill reminders arrive at</Text>
      <View className="flex-row flex-wrap gap-2">
        {REMINDER_HOURS.map((h) => (
          <Chip key={h} label={hourLabel(h)} selected={settings.hour === h} onPress={() => update({ hour: h })} />
        ))}
      </View>
      <Text className="mt-3 text-xs leading-4 text-faint">
        Scheduled on this phone, so your amounts never go through a notification service. The
        morning summary is refreshed each time you open the app.
      </Text>
    </Card>
  );
}
