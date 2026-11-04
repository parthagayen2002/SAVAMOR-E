import { router, type Href } from 'expo-router';
import { Pressable, Text, View } from 'react-native';

export type Stat = { label: string; value: string; sub?: string; tone?: 'ink' | 'warn' | 'danger'; href?: Href };

/** A row of three equal tiles for secondary numbers; tiles with `href` open the related screen. */
export function StatTiles({ stats }: { stats: [Stat, Stat, Stat] }) {
  return (
    <View className="flex-row gap-2.5">
      {stats.map((s) => {
        const tone = { ink: 'text-ink', warn: 'text-warn', danger: 'text-danger' }[s.tone ?? 'ink'];
        const body = (
          <>
            <Text className="text-xs font-medium text-muted" numberOfLines={1}>
              {s.label}
            </Text>
            <Text className={`mt-1 text-lg font-semibold ${tone}`} numberOfLines={1} adjustsFontSizeToFit>
              {s.value}
            </Text>
            {s.sub && (
              <Text className="mt-0.5 text-xs text-muted" numberOfLines={1}>
                {s.sub}
              </Text>
            )}
          </>
        );
        const cls = 'min-h-[84px] flex-1 rounded-2xl border border-line bg-surface p-3';
        return s.href ? (
          <Pressable
            key={s.label}
            className={`${cls} active:bg-raised`}
            accessibilityRole="button"
            accessibilityLabel={`${s.label}: ${s.value}${s.sub ? `, ${s.sub}` : ''}`}
            onPress={() => router.push(s.href!)}>
            {body}
          </Pressable>
        ) : (
          <View key={s.label} className={cls} accessible accessibilityLabel={`${s.label}: ${s.value}`}>
            {body}
          </View>
        );
      })}
    </View>
  );
}
