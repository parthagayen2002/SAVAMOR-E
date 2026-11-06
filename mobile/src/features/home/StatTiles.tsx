import { router, type Href } from 'expo-router';
import { View } from 'react-native';

import { PressableScale } from '@/components/motion';
import { useTheme } from '@/theme/ThemeProvider';
import { Text } from '@/components/Text';

export type Stat = {
  label: string;
  value: string;
  sub?: string;
  emoji?: string;
  tone?: 'ink' | 'warn' | 'danger';
  href?: Href;
};

/** A row of three equal tiles for secondary numbers; tiles with `href` open the related screen. */
export function StatTiles({ stats }: { stats: [Stat, Stat, Stat] }) {
  const { shadow } = useTheme();
  return (
    <View className="flex-row gap-2.5">
      {stats.map((s) => {
        const tone = { ink: 'text-ink', warn: 'text-warn', danger: 'text-danger' }[s.tone ?? 'ink'];
        const body = (
          <>
            <View className="flex-row items-center gap-1">
              {s.emoji && (
                <Text allowFontScaling={false} style={{ fontSize: 13 }} accessibilityElementsHidden>
                  {s.emoji}
                </Text>
              )}
              <Text className="flex-1 text-xs font-bold text-muted" numberOfLines={1}>
                {s.label}
              </Text>
            </View>
            <Text className={`mt-1 text-lg font-bold ${tone}`} numberOfLines={1} adjustsFontSizeToFit>
              {s.value}
            </Text>
            {s.sub && (
              <Text className="mt-0.5 text-xs text-muted" numberOfLines={1}>
                {s.sub}
              </Text>
            )}
          </>
        );
        const cls = 'min-h-[84px] flex-1 rounded-2xl border-3 border-outline bg-surface p-3';
        return s.href ? (
          <PressableScale
            key={s.label}
            containerStyle={{ flex: 1 }}
            className={cls}
            style={shadow.small}
            accessibilityRole="button"
            accessibilityLabel={`${s.label}: ${s.value}${s.sub ? `, ${s.sub}` : ''}`}
            onPress={() => router.push(s.href!)}>
            {body}
          </PressableScale>
        ) : (
          <View key={s.label} className={cls} style={shadow.small} accessible accessibilityLabel={`${s.label}: ${s.value}`}>
            {body}
          </View>
        );
      })}
    </View>
  );
}
