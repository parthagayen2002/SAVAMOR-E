import { router } from 'expo-router';
import { X } from 'lucide-react-native';
import { useState } from 'react';
import { TextInput, View } from 'react-native';

import { useBulkCreate, useCategories, useParseNatural } from '@/api/queries';
import { PressableScale, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Button, Card, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { CategoryPicker } from '@/features/imports/CategoryPicker';
import { categoryHint, draftsBlocked, draftsToSave, type EditableDraft } from '@/features/imports/present';
import { formatDayHeader, toISODate } from '@/lib/dates';
import { paiseToInput, parseRupees } from '@/lib/money';
import { FONT } from '@/theme/fonts';
import { useTheme } from '@/theme/ThemeProvider';

import { speechSupported } from './speech';
import { VoiceInput } from './VoiceInput';
import { KEYBOARD_MIC_HINT } from './voice';

/**
 * "chai 20, auto 80 yesterday" → editable drafts → save them all at once. With `voice` ("Say
 * it"), a mic fills the text box instead of the keyboard, and the words are read when you stop.
 */
export function TypeItPanel({ voice = false }: { voice?: boolean }) {
  const { colors } = useTheme();
  const toast = useToast();
  const parse = useParseNatural();
  const save = useBulkCreate();
  const categories = useCategories();
  const [text, setText] = useState('');
  const [drafts, setDrafts] = useState<EditableDraft[]>([]);
  const today = toISODate(new Date());

  const update = (key: string, change: Partial<EditableDraft>) =>
    setDrafts((ds) => ds.map((d) => (d.key === key ? { ...d, ...change } : d)));

  const canListen = voice && speechSupported();
  const read = (words: string = text) =>
    parse.mutate(words, {
      onSuccess: (r) => setDrafts(r.drafts.map((d, i) => ({ ...d, key: `${Date.now()}-${i}` }))),
      onError: (e) => toast({ message: errorMessage(e), tone: 'error' }),
    });

  const items = draftsToSave(drafts);
  const blocked = draftsBlocked(drafts);
  const visible = drafts.filter((d) => !d.removed);

  return (
    <View>
      {canListen && <VoiceInput onText={setText} onEnd={(words) => words.trim() && read(words)} />}
      <TextField
        label={voice ? 'What you said' : 'Type what you spent'}
        value={text}
        onChangeText={setText}
        placeholder={voice ? 'chai 20, uber 500' : 'chai 20, auto 80 yesterday, lunch 150 at canteen'}
        multiline
        style={{ minHeight: 84, textAlignVertical: 'top', paddingTop: 12 }}
        autoFocus={!canListen}
        accessibilityLabel={voice ? 'What you said' : 'Type what you spent'}
        hint={
          canListen
            ? 'Your phone turns your voice into text. Fix any word before saving.'
            : voice
              ? KEYBOARD_MIC_HINT
              : 'Separate items with commas. Dates like “yesterday” or “3 nov” work too.'
        }
      />
      <Button
        title={parse.isPending ? 'Reading…' : 'Read it'}
        onPress={() => read()}
        disabled={!text.trim()}
        loading={parse.isPending}
      />

      {visible.length > 0 && (
        <View className="mt-5 gap-3">
          <Text className="text-xs font-bold uppercase tracking-widest text-muted">Check before saving</Text>
          {visible.map((d, i) => (
            <Reveal key={d.key} order={i}>
              <Card flat className="gap-2">
                <View className="flex-row items-center gap-2">
                  <Text className="text-2xl font-bold text-muted">₹</Text>
                  <AmountInput
                    paise={d.amount_paise}
                    onChange={(paise) => update(d.key, { amount_paise: paise })}
                    label={`Amount for ${d.text}`}
                  />
                  <PressableScale
                    onPress={() => update(d.key, { removed: true })}
                    scaleTo={0.85}
                    accessibilityRole="button"
                    accessibilityLabel={`Remove ${d.text}`}
                    className="h-9 w-9 items-center justify-center rounded-full">
                    <X size={18} color={colors.muted} strokeWidth={2.6} />
                  </PressableScale>
                </View>
                <Text className="text-sm text-ink">
                  {[d.note, d.merchant && `at ${d.merchant}`].filter(Boolean).join(' ') || d.text} ·{' '}
                  <Text className="text-sm font-bold text-ink">{formatDayHeader(d.spent_on, today)}</Text>
                </Text>
                <CategoryPicker
                  value={d.category_id}
                  name={d.category_name}
                  hint={categoryHint(d.category_source)}
                  onChange={(id) =>
                    update(d.key, {
                      category_id: id,
                      category_name: categories.data?.find((c) => c.id === id)?.name ?? null,
                      category_source: 'rule',
                    })
                  }
                />
                {d.problems.map((p) => (
                  <Text key={p} className="text-xs font-semibold text-warn">
                    ⚠️ {p}
                  </Text>
                ))}
              </Card>
            </Reveal>
          ))}
          {blocked > 0 && (
            <Text className="text-sm text-muted">
              {blocked} {blocked === 1 ? 'item needs' : 'items need'} an amount and a category before saving.
            </Text>
          )}
          <Button
            title={items.length ? `Save ${items.length} ${items.length === 1 ? 'expense' : 'expenses'}` : 'Nothing to save yet'}
            disabled={items.length === 0}
            loading={save.isPending}
            onPress={() =>
              save.mutate(items, {
                onSuccess: (saved) => {
                  toast({ message: `Saved ${saved.length} ${saved.length === 1 ? 'expense' : 'expenses'}`, tone: 'success' });
                  router.back();
                },
                onError: (e) => toast({ message: errorMessage(e), tone: 'error' }),
              })
            }
          />
        </View>
      )}
    </View>
  );
}

/** Keeps what the user is typing ("12.") while passing on a valid amount (or null). */
export function AmountInput({ paise, onChange, label }: { paise: number | null; onChange: (p: number | null) => void; label: string }) {
  const { colors } = useTheme();
  const [text, setText] = useState(paise === null ? '' : paiseToInput(paise));
  return (
    <TextInput
      value={text}
      onChangeText={(t) => {
        setText(t);
        onChange(parseRupees(t));
      }}
      placeholder="amount"
      placeholderTextColor={colors.faint}
      keyboardType="decimal-pad"
      accessibilityLabel={label}
      className="min-w-0 flex-1 text-2xl text-ink"
      style={{ fontFamily: FONT.bold, fontWeight: 'normal' }}
    />
  );
}
