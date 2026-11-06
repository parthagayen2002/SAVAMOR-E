import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { useAddToWishlist } from '@/api/queries';
import type { Simulation } from '@/api/types';
import { Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Button, Card, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { simulatorItemName } from '@/features/wishlist/present';
import { formatINR } from '@/lib/money';

/** Shown when the answer is tight or over budget: park it for 48 hours instead of buying now. */
export function AddToWishlist({ sim, categoryName }: { sim: Simulation; categoryName: string | null }) {
  const add = useAddToWishlist();
  const [name, setName] = useState(simulatorItemName(categoryName));
  const [error, setError] = useState<string | null>(null);

  if (add.isSuccess) {
    return (
      <Reveal order={0}>
        <Card className="gap-3 bg-accent-soft">
          <Text className="text-[15px] leading-5 text-ink">
            ⏳ <Text className="font-bold text-ink">{add.data.name}</Text> is on your wishlist. It unlocks in 48 hours.
          </Text>
          <Button title="Open wishlist" variant="secondary" onPress={() => router.push('/wishlist')} />
        </Card>
      </Reveal>
    );
  }

  const submit = () => {
    if (!name.trim()) return setError('What is it? e.g. Concert ticket');
    setError(null);
    add.mutate(
      { name: name.trim(), price_paise: sim.price_paise, category_id: sim.category_id, origin: 'simulator' },
      { onError: (err) => setError(errorMessage(err)) },
    );
  };

  return (
    <Reveal order={4}>
      <Card className="gap-1">
        <Text className="text-base font-bold text-ink">Not sure? Wait 48 hours first.</Text>
        <Text className="mb-3 text-sm leading-5 text-muted">
          Put {formatINR(sim.price_paise)} on your wishlist instead. If you still want it in two days, you&apos;ll see
          whether it fits then.
        </Text>
        <TextField label="What is it?" value={name} onChangeText={setName} placeholder="e.g. Concert ticket" error={error} />
        <View>
          <Button title="Add to wishlist instead" loading={add.isPending} onPress={submit} />
        </View>
      </Card>
    </Reveal>
  );
}
