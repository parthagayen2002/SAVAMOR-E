import { useRef, useState } from 'react';
import { Keyboard, ScrollView, View } from 'react-native';

import { useCategories, useDashboard, useSimulate } from '@/api/queries';
import { Art } from '@/components/Art';
import { Pop } from '@/components/motion';
import { Screen } from '@/components/Screen';
import { Text } from '@/components/Text';
import { Button, Card, Chip, SectionTitle, TextField, type TextInputRef } from '@/components/ui/primitives';
import { ErrorState } from '@/components/ui/states';
import { AddToWishlist } from '@/features/simulator/AddToWishlist';
import { SimulationResult } from '@/features/simulator/SimulationResult';
import { whenOptions } from '@/features/simulator/present';
import { shouldOfferWishlist } from '@/features/wishlist/present';
import { toISODate } from '@/lib/dates';
import { formatINR, parseRupees } from '@/lib/money';
import { categoryVisual } from '@/lib/visuals';

const QUICK_PRICES = [50_000, 200_000, 500_000, 1_500_000];

/** "Can I afford it?": type a price, optionally what and when, and see before → after. */
export default function SimulatorScreen() {
  const dashboard = useDashboard();
  const categories = useCategories();
  const simulate = useSimulate();
  const priceRef = useRef<TextInputRef>(null);

  const [price, setPrice] = useState('');
  const [categoryId, setCategoryId] = useState<string | null>(null);
  const today = dashboard.data?.cycle.today ?? toISODate(new Date());
  const [day, setDay] = useState<string | null>(null); // null = today
  const [error, setError] = useState<string | null>(null);

  const options = dashboard.data ? whenOptions(today, dashboard.data.cycle.end) : [];
  const planned = day ?? today;

  const run = (overridePrice?: number) => {
    const paise = overridePrice ?? parseRupees(price);
    if (paise === null) {
      setError('Enter a price like 2500');
      priceRef.current?.focus();
      return;
    }
    setError(null);
    Keyboard.dismiss();
    simulate.mutate({
      price_paise: paise,
      category_id: categoryId,
      planned_date: planned === today ? null : planned,
    });
  };

  return (
    <Screen title="Can I afford it?">
      <Text className="mb-4 text-[15px] leading-5 text-muted">
        Try a purchase before you make it. Nothing is saved.
      </Text>

      <Card>
        <TextField
          ref={priceRef}
          big
          prefix="₹"
          value={price}
          onChangeText={(t) => {
            setPrice(t);
            if (error) setError(null);
          }}
          placeholder="0"
          keyboardType="decimal-pad"
          returnKeyType="done"
          onSubmitEditing={() => run()}
          accessibilityLabel="Price in rupees"
          error={error}
        />
        <View className="-mt-1 mb-1 flex-row flex-wrap gap-2">
          {QUICK_PRICES.map((p) => (
            <Chip
              key={p}
              label={formatINR(p)}
              selected={parseRupees(price) === p}
              onPress={() => {
                setPrice(String(p / 100));
                run(p);
              }}
            />
          ))}
        </View>

        <Text className="mb-2 mt-4 text-sm font-semibold text-muted">What is it? (optional)</Text>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerClassName="gap-2 pr-2">
          {(categories.data ?? []).map((c) => {
            const selected = c.id === categoryId;
            return (
              <Chip
                key={c.id}
                label={c.name}
                selected={selected}
                icon={
                  <Pop trigger={selected} only={selected} wiggle>
                    <Art visual={categoryVisual(c.name, c.icon)} size={24} />
                  </Pop>
                }
                onPress={() => setCategoryId(selected ? null : c.id)}
              />
            );
          })}
        </ScrollView>

        {options.length > 1 && (
          <>
            <Text className="mb-2 mt-4 text-sm font-semibold text-muted">When?</Text>
            <View className="flex-row flex-wrap gap-2">
              {options.map((o) => (
                <Chip key={o.value} label={o.label} selected={planned === o.value} onPress={() => setDay(o.value)} />
              ))}
            </View>
          </>
        )}

        <View className="mt-5">
          <Button title={simulate.isPending ? 'Checking…' : 'Check it'} onPress={() => run()} loading={simulate.isPending} />
        </View>
      </Card>

      <View className="mt-4">
        {simulate.error ? (
          <Card>
            <ErrorState error={simulate.error} onRetry={() => run()} />
          </Card>
        ) : simulate.data ? (
          <>
            <SectionTitle>The answer</SectionTitle>
            <SimulationResult sim={simulate.data} />
            {shouldOfferWishlist(simulate.data) && (
              <View className="mt-3">
                <AddToWishlist
                  key={`${simulate.data.price_paise}-${simulate.data.category_id}-${simulate.data.planned_date}`}
                  sim={simulate.data}
                  categoryName={categories.data?.find((c) => c.id === simulate.data?.category_id)?.name ?? null}
                />
              </View>
            )}
          </>
        ) : (
          <Card flat className="items-center gap-2 border-dashed py-6">
            <Text allowFontScaling={false} style={{ fontSize: 40 }} accessibilityElementsHidden>
              🛍️
            </Text>
            <Text className="text-center text-[15px] font-bold text-ink">Phone, trip, concert tickets?</Text>
            <Text className="text-center text-sm leading-5 text-muted">
              See how it changes today&apos;s safe amount, your budget, your savings and the earliest date it fits.
            </Text>
          </Card>
        )}
      </View>
    </Screen>
  );
}
