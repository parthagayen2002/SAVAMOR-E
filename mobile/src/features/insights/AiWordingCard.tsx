import { Switch, View } from 'react-native';

import { useFeatures } from '@/api/queries';
import { Text } from '@/components/Text';
import { Card } from '@/components/ui/primitives';
import { useAiWording } from '@/lib/localFlag';
import { useTheme } from '@/theme/ThemeProvider';

/** Settings → Insights: optional AI rewording, with what it sends spelled out. */
export function AiWordingCard() {
  const { colors } = useTheme();
  const features = useFeatures();
  const [on, setOn] = useAiWording();
  const available = features.data?.ai_rephrase === true;

  return (
    <Card>
      <View className="min-h-[60px] flex-row items-center gap-3">
        <View className="flex-1">
          <Text className="text-base font-semibold text-ink">Friendlier wording (AI)</Text>
          <Text className="text-sm leading-5 text-muted">
            {available
              ? 'Rewords insights and the morning summary to sound more natural.'
              : 'Not switched on for this server.'}
          </Text>
        </View>
        <Switch
          value={on && available}
          onValueChange={setOn}
          disabled={!available}
          accessibilityLabel="Friendlier wording (AI)"
          trackColor={{ false: colors.line, true: colors.mint }}
          thumbColor={on && available ? colors.outline : colors.surface}
          ios_backgroundColor={colors.line}
        />
      </View>
      <Text className="mt-2 text-xs leading-4 text-faint">
        When on, the text of each insight and the amounts and shop names in it are sent to Anthropic&apos;s Claude to
        reword. Nothing else about you is sent. Every number in the new wording is checked against your data; anything
        that doesn&apos;t match is thrown away and the original is shown.
      </Text>
    </Card>
  );
}
