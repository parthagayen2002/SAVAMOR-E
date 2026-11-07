import { X } from 'lucide-react-native';
import { useState } from 'react';
import { View } from 'react-native';

import { useDismissInsight, useInsights, useRestoreInsights } from '@/api/queries';
import type { Insight } from '@/api/types';
import { Pop, PressableScale, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Badge, Button, Card } from '@/components/ui/primitives';
import { ErrorState, Skeleton } from '@/components/ui/states';
import { useTheme } from '@/theme/ThemeProvider';

import { insightLook, whyLabel } from './present';
import { WhySheet } from './WhySheet';

/** Findings about this cycle, most urgent first; each opens its "Why?" sheet. */
export function InsightsPanel() {
  const insights = useInsights();
  const dismiss = useDismissInsight();
  const restore = useRestoreInsights();
  const [open, setOpen] = useState<Insight | null>(null);

  if (insights.isPending) {
    return (
      <View className="mt-4 gap-3">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} height={130} className="rounded-2xl" />
        ))}
      </View>
    );
  }
  if (insights.error) {
    return (
      <Card className="mt-4">
        <ErrorState error={insights.error} onRetry={insights.refetch} />
      </Card>
    );
  }
  const { insights: cards, dismissed_count, method } = insights.data;

  return (
    <View className="mt-4 gap-3">
      {cards.length === 0 ? (
        <Card className="items-center gap-2 py-6">
          <Text allowFontScaling={false} style={{ fontSize: 40 }} accessibilityElementsHidden>
            🌿
          </Text>
          <Text className="text-center text-[15px] font-bold text-ink">Nothing unusual this cycle</Text>
          <Text className="text-center text-sm leading-5 text-muted">
            No odd purchases, no limits at risk and no big changes from last cycle.
          </Text>
        </Card>
      ) : (
        cards.map((c, i) => (
          <Reveal key={c.id} order={i}>
            <InsightCard insight={c} onWhy={() => setOpen(c)} onDismiss={() => dismiss.mutate(c.id)} />
          </Reveal>
        ))
      )}

      {dismissed_count > 0 && (
        <Button
          variant="ghost"
          title={`Show ${dismissed_count} hidden ${dismissed_count === 1 ? 'insight' : 'insights'}`}
          onPress={() => restore.mutate()}
          loading={restore.isPending}
        />
      )}
      <Text className="px-1 text-xs leading-4 text-faint">{method}</Text>
      <WhySheet insight={open} onClose={() => setOpen(null)} />
    </View>
  );
}

function InsightCard({ insight, onWhy, onDismiss }: { insight: Insight; onWhy: () => void; onDismiss: () => void }) {
  const { colors } = useTheme();
  const look = insightLook(insight);
  return (
    <Card className={look.tone === 'danger' ? 'bg-danger-fill' : ''}>
      <View className="flex-row items-start gap-3">
        <Pop trigger={insight.id} wiggle>
          <Text allowFontScaling={false} style={{ fontSize: 28, lineHeight: 34 }} accessibilityElementsHidden>
            {look.emoji}
          </Text>
        </Pop>
        <View className="flex-1">
          <Badge label={look.badge} tone={look.tone} />
          <Text className="mt-1.5 text-[17px] font-bold leading-6 text-ink">{insight.title}</Text>
        </View>
        <PressableScale
          onPress={onDismiss}
          scaleTo={0.85}
          haptic
          accessibilityRole="button"
          accessibilityLabel={`Hide: ${insight.title}`}
          className="h-9 w-9 items-center justify-center rounded-full">
          <X size={18} color={colors.muted} strokeWidth={2.6} />
        </PressableScale>
      </View>
      <Text className="mt-2 text-[15px] leading-5 text-ink">{insight.body}</Text>
      {insight.body_source === 'ai' && (
        <Text className="mt-1 text-xs text-faint" accessibilityLabel="Reworded by AI. Every number was checked against your data.">
          ✨ Reworded by AI · numbers checked
        </Text>
      )}
      {insight.counterfactual && (
        <View className="mt-3 rounded-xl border-2 border-dashed border-outline bg-bg p-3">
          <Text className="text-xs font-bold text-muted">💡 What if</Text>
          <Text className="mt-0.5 text-sm leading-5 text-ink">{insight.counterfactual.text}</Text>
        </View>
      )}
      <View className="mt-3 flex-row">
        <Button variant="secondary" title={whyLabel(insight)} onPress={onWhy} />
      </View>
    </Card>
  );
}
