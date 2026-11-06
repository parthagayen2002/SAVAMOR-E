import { router, type Href } from 'expo-router';
import { ChartLine, ChevronRight, Info, Landmark, PiggyBank, Sprout, Repeat, Settings, Sparkles, Target, Wallet } from 'lucide-react-native';
import { View } from 'react-native';

import { Screen } from '@/components/Screen';
import { APP_NAME } from '@/constants/brand';
import { Card, ListRow } from '@/components/ui/primitives';
import { useTheme } from '@/theme/ThemeProvider';

export default function MoreScreen() {
  const { colors } = useTheme();
  const icon = (Icon: typeof Wallet) => (
    <View className="h-10 w-10 items-center justify-center rounded-xl border-2 border-outline bg-accent-soft">
      <Icon size={20} color={colors.accent} />
    </View>
  );
  const chevron = <ChevronRight size={18} color={colors.faint} />;
  const go = (href: Href) => () => router.push(href);

  return (
    <Screen title="More">
      <Card className="py-1">
        <ListRow title="Budget & category limits" left={icon(Wallet)} right={chevron} onPress={go('/budget')} />
        <ListRow title="Savings goals" left={icon(PiggyBank)} right={chevron} onPress={go('/goals')} />
        <ListRow title="Bills & subscriptions" left={icon(Repeat)} right={chevron} onPress={go('/bills')} />
        <ListRow
          title="My savings"
          subtitle="Stocks, SIP, LIC, FD, PPF, gold + your cover"
          left={icon(Sprout)}
          right={chevron}
          onPress={go('/savings')}
        />
        <ListRow title="EMIs & insurance" subtitle="Loans and policies" left={icon(Landmark)} right={chevron} onPress={go('/money')} />
        <ListRow title="Settings" left={icon(Settings)} right={chevron} onPress={go('/settings')} />
      </Card>
      <Card className="mt-4 py-1">
        <ListRow
          title="Import from SMS or statement"
          subtitle="Paste bank SMS or pick a CSV, then review"
          left={icon(Sparkles)}
          right={chevron}
          onPress={go('/import')}
        />
        <ListRow
          title="Model leaderboard"
          subtitle="Insights → Forecast"
          left={icon(ChartLine)}
          right={chevron}
          onPress={go('/insights')}
        />
        <ListRow
          title="Wishlist"
          subtitle="Wait 48 hours before you buy"
          left={icon(Target)}
          right={chevron}
          onPress={go('/wishlist')}
        />
      </Card>
      <Card className="mt-4 py-1">
        <ListRow title={`About ${APP_NAME}`} subtitle="Version, credits and contact" left={icon(Info)} right={chevron} onPress={go('/about')} />
      </Card>
    </Screen>
  );
}
