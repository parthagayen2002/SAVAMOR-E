import { Switch, View } from 'react-native';

import { Text } from '@/components/Text';
import { Card } from '@/components/ui/primitives';
import { useToast } from '@/components/ui/Toast';
import { APP_NAME } from '@/constants/brand';
import { useTheme } from '@/theme/ThemeProvider';

import { useAppLockSetting } from './AppLock';
import { confirmIdentity, lockAvailable, lockSupported } from './auth';
import { failureMessage } from './rules';

/** Settings → Security. Both turning on and turning off need a successful check. */
export function LockSettingCard() {
  const { colors } = useTheme();
  const toast = useToast();
  const [on, setOn] = useAppLockSetting();

  const toggle = async (next: boolean) => {
    if (next && !(await lockAvailable())) {
      toast({ message: failureMessage('not_set_up'), tone: 'error' });
      return;
    }
    const r = await confirmIdentity(next ? 'Turn on App lock' : 'Turn off App lock');
    if (!r.ok) {
      toast({ message: failureMessage(r.failure), tone: 'error' });
      return;
    }
    setOn(next);
    toast({ message: next ? 'App lock on' : 'App lock off', tone: 'success' });
  };

  return (
    <Card>
      <View className="min-h-[60px] flex-row items-center gap-3">
        <View className="flex-1">
          <Text className="text-base font-semibold text-ink">App lock</Text>
          <Text className="text-sm leading-5 text-muted">
            Ask for your fingerprint, face or phone PIN when {APP_NAME} opens{lockSupported ? '' : ' (phone app only)'}.
          </Text>
        </View>
        <Switch
          value={on}
          onValueChange={toggle}
          disabled={!lockSupported}
          accessibilityLabel="App lock"
          trackColor={{ false: colors.line, true: colors.mint }}
          thumbColor={on ? colors.outline : colors.surface}
          ios_backgroundColor={colors.line}
        />
      </View>
      <Text className="mt-2 text-xs leading-4 text-faint">
        Checked by your phone; {APP_NAME} never sees your fingerprint. Coming back within 30 seconds doesn&apos;t ask again.
      </Text>
    </Card>
  );
}
