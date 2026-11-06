import Constants from 'expo-constants';
import { Camera } from 'lucide-react-native';
import { View } from 'react-native';

import { Logo, Tagline, useOpenInstagram, Wordmark } from '@/components/brand';
import { Screen } from '@/components/Screen';
import { Text } from '@/components/Text';
import { Button, Card } from '@/components/ui/primitives';
import { CONTACT_LINE, DEVELOPER_CREDIT, INSTAGRAM_HANDLE } from '@/constants/brand';
import { useTheme } from '@/theme/ThemeProvider';

export default function AboutScreen() {
  const { colors } = useTheme();
  const openInstagram = useOpenInstagram();
  const version = Constants.expoConfig?.version ?? '—';

  return (
    <Screen edges={[]}>
      <View className="items-center pt-6">
        <Logo size={96} variant="mint" />
        <View className="mt-3">
          <Wordmark size={40} />
        </View>
        <Tagline className="mt-2" />
        <Text className="mt-3 text-sm text-faint">Version {version}</Text>
      </View>

      <Card className="mt-8">
        <Text className="text-center text-lg font-bold text-ink">{DEVELOPER_CREDIT}</Text>
        <Button
          title={`Message me on Instagram · @${INSTAGRAM_HANDLE}`}
          icon={<Camera size={18} color={colors['on-accent']} />}
          className="mt-4"
          accessibilityRole="link"
          onPress={openInstagram}
        />
        <Text className="mt-4 text-center text-[15px] leading-5 text-muted">{CONTACT_LINE}</Text>
      </Card>
    </Screen>
  );
}
