import { Hourglass, Trash2 } from 'lucide-react-native';
import { useEffect, useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { useAddToWishlist, useWishlist, useWishlistAction } from '@/api/queries';
import type { WishlistItem } from '@/api/types';
import { PressableScale, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Badge, Button, Card, ProgressBar, SectionTitle, TextField } from '@/components/ui/primitives';
import { EmptyState, ErrorState, Skeleton, errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { CategoryPicker } from '@/features/imports/CategoryPicker';
import { ReminderSwitch } from '@/features/reminders/ReminderControls';
import {
  coolingProgress,
  countdownLabel,
  decidedLabel,
  fitBadge,
  fitTone,
  savedLine,
  wishlistSections,
} from '@/features/wishlist/present';
import { formatINR, parseRupees } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

/** Re-render every minute so the cooling bars move. */
function useNow(intervalMs = 60_000) {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), intervalMs);
    return () => clearInterval(t);
  }, [intervalMs]);
  return now;
}

export default function WishlistScreen() {
  const wishlist = useWishlist();
  const add = useAddToWishlist();
  const action = useWishlistAction();
  const toast = useToast();
  const { colors, shadow } = useTheme();
  const now = useNow();

  const [adding, setAdding] = useState(false);
  const [name, setName] = useState('');
  const [price, setPrice] = useState('');
  const [category, setCategory] = useState<{ id: string; name: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<string | null>(null);

  const submit = () => {
    const paise = parseRupees(price);
    if (!name.trim() || paise === null) return setError('Give it a name and a price');
    setError(null);
    add.mutate(
      { name: name.trim(), price_paise: paise, category_id: category?.id ?? null },
      {
        onSuccess: (item) => {
          toast({ message: `Added. ${item.name} unlocks in 48 h.`, tone: 'success' });
          setAdding(false);
          setName('');
          setPrice('');
          setCategory(null);
        },
        onError: (err) => setError(errorMessage(err)),
      },
    );
  };

  const act = (item: WishlistItem, kind: 'buy' | 'drop' | 'wait' | 'remove') => {
    setPending(`${item.id}-${kind}`);
    action.mutate(
      { id: item.id, action: kind },
      {
        onSuccess: () => {
          const msg = {
            buy: `Recorded ${formatINR(item.price_paise)} for ${item.name} as an expense`,
            drop: `Skipped ${item.name}. ${formatINR(item.price_paise)} not spent 🎉`,
            wait: `OK, another day to think about ${item.name}`,
            remove: `Removed ${item.name}`,
          }[kind];
          toast({ message: msg, tone: 'success' });
        },
        onError: (err) => toast({ message: errorMessage(err), tone: 'error' }),
        onSettled: () => setPending(null),
      },
    );
  };

  if (wishlist.isPending) {
    return (
      <View className="flex-1 gap-4 bg-bg p-4">
        <Skeleton height={110} />
        <Skeleton height={140} />
      </View>
    );
  }
  if (wishlist.error) return <ErrorState error={wishlist.error} onRetry={wishlist.refetch} />;

  const data = wishlist.data;
  const sections = wishlistSections(data.items);
  const saved = savedLine(data.summary);

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="gap-3 p-4 pb-16" keyboardShouldPersistTaps="handled">
        <Card className="bg-accent-soft">
          <View className="flex-row items-center gap-3">
            <Text allowFontScaling={false} style={{ fontSize: 34 }} accessibilityElementsHidden>
              ⏳
            </Text>
            <Text className="flex-1 text-[15px] leading-5 text-ink">
              Want something? Put it here and wait {data.cooling_hours} hours. If you still want it then, buy it. Many
              wants fade in a day or two.
            </Text>
          </View>
          {saved && (
            <View className="mt-3 rounded-xl border-2 border-outline bg-sun px-3 py-2">
              <Text className="text-sm font-semibold text-on-accent">🎉 {saved}</Text>
            </View>
          )}
        </Card>

        {adding ? (
          <Card>
            <Text className="mb-3 text-lg font-bold text-ink">What do you want?</Text>
            <TextField label="Item" value={name} onChangeText={setName} placeholder="e.g. Wireless earbuds" autoFocus />
            <TextField label="Price" prefix="₹" keyboardType="decimal-pad" value={price} onChangeText={setPrice} placeholder="2,499" />
            <Text className="mb-2 text-sm font-semibold text-muted">Category (optional)</Text>
            <CategoryPicker
              value={category?.id ?? null}
              name={category?.name ?? null}
              hint={null}
              onChange={(id, catName) => setCategory({ id, name: catName })}
            />
            {error && <Text className="mt-3 text-[15px] text-danger">{error}</Text>}
            <View className="mt-4 flex-row gap-2">
              <Button title="Cancel" variant="secondary" className="flex-1" onPress={() => setAdding(false)} />
              <Button title="Add" className="flex-1" loading={add.isPending} onPress={submit} />
            </View>
          </Card>
        ) : (
          <Button title="Add to wishlist" onPress={() => setAdding(true)} />
        )}

        <Card className="py-1">
          <ReminderSwitch which="wishlist" title="Remind me" subtitle="A notification when an item's wait is over." />
        </Card>

        {sections.length === 0 && !adding && (
          <EmptyState
            icon={<Hourglass color={colors.accent} size={26} />}
            title="Nothing on your wishlist"
            body="Add something you're tempted to buy. You can also add it from Can I afford it? when the answer is tight."
          />
        )}

        {sections.map((section) => (
          <View key={section.key}>
            <SectionTitle>{section.title}</SectionTitle>
            <View className="gap-3">
              {section.items.map((item, i) => (
                <Reveal key={item.id} order={i}>
                  <Card className="gap-2" style={section.key === 'decided' ? undefined : shadow.card} flat={section.key === 'decided'}>
                    <View className="flex-row items-start gap-2">
                      <View className="flex-1">
                        <Text className={`text-base font-bold ${section.key === 'decided' ? 'text-muted' : 'text-ink'}`}>{item.name}</Text>
                        <Text className="text-sm text-muted">
                          {formatINR(item.price_paise)}
                          {item.category_name ? ` · ${item.category_name}` : ''}
                        </Text>
                      </View>
                      {item.fit && <Badge label={fitBadge(item.fit.status)} tone={fitTone(item.fit.status)} />}
                      {section.key === 'decided' && (
                        <>
                          <Badge label={decidedLabel(item)} tone={item.state === 'dropped' ? 'ok' : 'neutral'} />
                          <PressableScale
                            scaleTo={0.8}
                            hitSlop={12}
                            accessibilityRole="button"
                            accessibilityLabel={`Remove ${item.name} from the list`}
                            onPress={() => act(item, 'remove')}>
                            <Trash2 size={18} color={colors.muted} />
                          </PressableScale>
                        </>
                      )}
                    </View>

                    {item.fit && <Text className="text-sm leading-5 text-muted">{item.fit.message}</Text>}

                    {item.state === 'cooling' && (
                      <>
                        <ProgressBar value={coolingProgress(item, now)} />
                        <View className="flex-row items-center justify-between">
                          <Text className="text-sm font-semibold text-ink">⏳ {countdownLabel(item.hours_left)}</Text>
                          <Button
                            title="Drop it"
                            variant="ghost"
                            className="min-h-[40px] px-2"
                            loading={pending === `${item.id}-drop`}
                            onPress={() => act(item, 'drop')}
                          />
                        </View>
                      </>
                    )}

                    {item.state === 'ready' && (
                      <View className="mt-1 gap-2">
                        <View className="flex-row gap-2">
                          <Button title="Buy it" className="flex-1" loading={pending === `${item.id}-buy`} onPress={() => act(item, 'buy')} />
                          <Button title="Drop it" variant="secondary" className="flex-1" loading={pending === `${item.id}-drop`} onPress={() => act(item, 'drop')} />
                        </View>
                        <Button title="Still thinking (+1 day)" variant="ghost" loading={pending === `${item.id}-wait`} onPress={() => act(item, 'wait')} />
                      </View>
                    )}
                  </Card>
                </Reveal>
              ))}
            </View>
          </View>
        ))}

        <Text className="mt-2 text-center text-xs text-faint">{data.disclaimer}</Text>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
