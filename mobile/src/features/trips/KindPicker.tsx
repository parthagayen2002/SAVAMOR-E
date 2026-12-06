/** What a trip expense was for: big picture tiles (train, hotel, food…), plus kinds of your own.
 *  Long-press one of your own to delete it; its expenses move to Other. */
import { useState } from 'react';
import { View } from 'react-native';

import { ApiError } from '@/api/client';
import { useAddTripKind, useDeleteTripKind } from '@/api/queries';
import type { TripKind } from '@/api/types';
import { Art } from '@/components/Art';
import { Pop } from '@/components/motion';
import { Text } from '@/components/Text';
import { Button, Card, Chip, Sticker, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import type { Visual } from '@/lib/visuals';

import { confirmDestructive } from './confirm';
import { kindChoice, kindVisual, sameKind, type KindChoice } from './present';

/** The "＋ Your own" tile's picture (tint: the palette's amber). */
const YOUR_OWN: Visual = { emoji: '＋', tint: 2, scene: 'Your own' };
/** One tap fills the emoji field; any emoji can still be typed. */
const SUGGESTED_EMOJI = ['🏄', '🎢', '⛽', '🅿️', '🚤', '💊', '🎁', '🧳'];

function Tile({
  label,
  visual,
  selected,
  onPress,
  onLongPress,
  hint,
}: {
  label: string;
  visual: Visual;
  selected: boolean;
  onPress: () => void;
  onLongPress?: () => void;
  hint?: string;
}) {
  return (
    <Sticker
      containerStyle={{ width: '31.5%' }}
      accessibilityRole="button"
      accessibilityState={{ selected }}
      accessibilityLabel={label}
      accessibilityHint={hint}
      accessibilityActions={onLongPress ? [{ name: 'delete', label: 'Delete' }] : undefined}
      onAccessibilityAction={onLongPress ? () => onLongPress() : undefined}
      onPress={onPress}
      onLongPress={onLongPress}
      className={`min-h-[88px] items-center justify-center gap-1.5 rounded-2xl border-3 border-outline px-1 py-2.5 ${
        selected ? 'bg-mint' : 'bg-surface'
      }`}>
      <Pop trigger={selected} only={selected} wiggle>
        <Art visual={visual} size={40} />
      </Pop>
      <Text className={`text-center text-xs font-bold ${selected ? 'text-on-accent' : 'text-ink'}`} numberOfLines={2}>
        {label}
      </Text>
    </Sticker>
  );
}

export function KindPicker({
  kinds,
  selected,
  onSelect,
}: {
  kinds: TripKind[];
  selected: KindChoice | null;
  onSelect: (choice: KindChoice) => void;
}) {
  const add = useAddTripKind();
  const remove = useDeleteTripKind();
  const toast = useToast();
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState('');
  const [emoji, setEmoji] = useState('');
  const [error, setError] = useState<string | null>(null);

  const close = () => {
    setAdding(false);
    setName('');
    setEmoji('');
    setError(null);
  };

  const submit = () => {
    if (!name.trim() || !emoji.trim()) return setError('Give it a name and an emoji');
    add.mutate(
      { name: name.trim(), emoji: emoji.trim() },
      {
        onSuccess: (kind) => {
          onSelect(kindChoice(kind));
          close();
        },
        onError: (err) => setError(err instanceof ApiError ? err.friendly : errorMessage(err)),
      },
    );
  };

  const askDelete = (k: TripKind) =>
    confirmDestructive(`Delete ${k.name}?`, 'Its expenses move to Other.', 'Delete', () =>
      remove.mutate(k.id, {
        onSuccess: () => {
          if (sameKind(selected, k)) onSelect({ kind: 'other', custom_kind_id: null });
          toast({ message: `Deleted ${k.name}` });
        },
        onError: (err) => toast({ message: errorMessage(err), tone: 'error' }),
      }),
    );

  return (
    <View>
      <View className="flex-row flex-wrap gap-2">
        {kinds.map((k) => (
          <Tile
            key={k.id}
            label={k.name}
            visual={kindVisual(k)}
            selected={sameKind(selected, k)}
            onPress={() => onSelect(kindChoice(k))}
            onLongPress={k.custom ? () => askDelete(k) : undefined}
            hint={k.custom ? 'Long press to delete' : undefined}
          />
        ))}
        <Tile label="Your own" visual={YOUR_OWN} selected={adding} onPress={() => (adding ? close() : setAdding(true))} />
      </View>

      {adding && (
        <Card className="mt-4">
          <Text className="mb-3 text-lg font-bold text-ink">Your own kind</Text>
          <TextField label="Name" value={name} onChangeText={setName} placeholder="e.g. Surfing" maxLength={30} autoFocus />
          <TextField
            label="Emoji"
            value={emoji}
            onChangeText={setEmoji}
            placeholder="🏄"
            maxLength={16}
            hint="Tap one below or type your own"
          />
          <View className="mb-2 flex-row flex-wrap gap-2">
            {SUGGESTED_EMOJI.map((e) => (
              <Chip key={e} label={e} selected={emoji === e} onPress={() => setEmoji(e)} />
            ))}
          </View>
          {error && (
            <Text accessibilityRole="alert" className="mt-2 text-[15px] text-danger">
              {error}
            </Text>
          )}
          <View className="mt-4 flex-row gap-2">
            <Button title="Cancel" variant="secondary" className="flex-1" onPress={close} />
            <Button title="Add" className="flex-1" loading={add.isPending} onPress={submit} />
          </View>
        </Card>
      )}
    </View>
  );
}
