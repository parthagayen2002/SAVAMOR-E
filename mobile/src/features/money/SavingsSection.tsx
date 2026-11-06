import { Trash2 } from 'lucide-react-native';
import { useState } from 'react';
import { View } from 'react-native';

import { api } from '@/api/endpoints';
import { useSavingsMutation } from '@/api/queries';
import type { PlanKind, SavingsOverview, SavingsPlan } from '@/api/types';
import { DayPicker } from '@/components/DayPicker';
import { PressableScale, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Badge, Button, Card, Chip, Segmented, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { formatShortDate } from '@/lib/dates';
import { formatINR, parseRupees } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

import { MONTHS, PLAN_KINDS, dueLabel, kindInfo, planLine, valueLine } from './present';

const rupees = (p: number) => formatINR(p, { decimals: 0 });

export function SavingsSection({ data }: { data: SavingsOverview }) {
  const [adding, setAdding] = useState(false);
  const t = data.totals;
  return (
    <View className="gap-3">
      <Card className="bg-accent-soft">
        <Text className="text-sm font-semibold text-muted">Saved this month</Text>
        <Text className="text-3xl font-bold text-ink">{rupees(t.this_cycle_paise)}</Text>
        <Text className="mt-1 text-sm text-ink">
          {data.fy_label}: {rupees(t.this_fy_paise)} · Total put in: {rupees(t.put_in_paise)}
        </Text>
        {t.regular_monthly_paise > 0 && (
          <Text className="mt-1 text-sm text-ink">Regular savings: {rupees(t.regular_monthly_paise)} a month</Text>
        )}
        {t.value_paise !== null && (
          <Text className="mt-1 text-sm text-ink">
            Value you entered for {t.value_known_for === 1 ? '1 plan' : `${t.value_known_for} plans`}: {rupees(t.value_paise)}
          </Text>
        )}
      </Card>
      {adding ? <PlanForm onDone={() => setAdding(false)} /> : <Button title="Add a savings plan" onPress={() => setAdding(true)} />}
      {data.plans.map((p, i) => (
        <Reveal key={p.id} order={i}>
          <PlanCard plan={p} />
        </Reveal>
      ))}
      {data.plans.length === 0 && !adding && (
        <Text className="px-2 text-center text-sm leading-5 text-muted">
          SIP, LIC, FD, RD, PPF, stocks or gold: add what you put money into, and tick it off each month.
        </Text>
      )}
      <Text className="px-2 text-center text-xs leading-4 text-faint">{data.note}</Text>
    </View>
  );
}

function PlanCard({ plan }: { plan: SavingsPlan }) {
  const { colors } = useTheme();
  const toast = useToast();
  const [mode, setMode] = useState<'none' | 'money' | 'value'>('none');
  const [amount, setAmount] = useState('');
  const [error, setError] = useState<string | null>(null);
  const kind = kindInfo(plan.kind);

  const mark = useSavingsMutation((occurrence: string) => api.savings.addEntry(plan.id, { occurrence_date: occurrence }));
  const addMoney = useSavingsMutation((paise: number) => api.savings.addEntry(plan.id, { amount_paise: paise }));
  const setValue = useSavingsMutation((paise: number | null) => api.savings.update(plan.id, { current_value_paise: paise }));
  const remove = useSavingsMutation(() => api.savings.remove(plan.id));

  const fail = (err: unknown) => toast({ message: errorMessage(err), tone: 'error' });

  const submit = () => {
    const paise = parseRupees(amount);
    if (paise === null) return setError('Enter an amount');
    setError(null);
    const done = () => {
      setMode('none');
      setAmount('');
    };
    if (mode === 'money') {
      addMoney.mutate(paise, { onSuccess: () => (toast({ message: `Saved ${rupees(paise)} in ${plan.name}`, tone: 'success' }), done()), onError: fail });
    } else {
      setValue.mutate(paise, { onSuccess: done, onError: fail });
    }
  };

  const value = valueLine(plan);
  return (
    <Card className={`gap-2 ${plan.is_active ? '' : 'opacity-60'}`}>
      <View className="flex-row items-start gap-3">
        <Text allowFontScaling={false} style={{ fontSize: 28 }} accessibilityElementsHidden>
          {kind.emoji}
        </Text>
        <View className="flex-1">
          <Text className="text-base font-bold text-ink">{plan.name}</Text>
          <Text className="text-sm text-muted">
            {kind.label}
            {plan.provider ? ` · ${plan.provider}` : ''}
          </Text>
        </View>
        {!plan.is_active && <Badge label="Stopped" />}
        <PressableScale
          scaleTo={0.8}
          hitSlop={12}
          accessibilityRole="button"
          accessibilityLabel={`Delete ${plan.name} and its records`}
          onPress={() => remove.mutate(undefined, { onSuccess: () => toast({ message: `Deleted ${plan.name}` }), onError: fail })}>
          <Trash2 size={18} color={colors.muted} />
        </PressableScale>
      </View>
      <Text className="text-sm text-ink">{planLine(plan)}</Text>
      {plan.cover_paise !== null && <Text className="text-sm text-muted">🛡️ {rupees(plan.cover_paise)} life cover</Text>}
      {value && <Text className="text-sm text-muted">{value}</Text>}

      {plan.due_this_cycle.map((d) => (
        <View key={d.occurrence_date} className="flex-row items-center justify-between rounded-xl border-2 border-line bg-raised px-3 py-2">
          <Text className="text-sm font-semibold text-ink">
            {formatShortDate(d.occurrence_date)} · {dueLabel(d.status)}
          </Text>
          {d.status !== 'saved' && (
            <Button
              title="Mark saved"
              variant="secondary"
              className="min-h-[40px] px-3"
              loading={mark.isPending && mark.variables === d.occurrence_date}
              onPress={() => mark.mutate(d.occurrence_date, { onError: fail })}
            />
          )}
        </View>
      ))}

      {mode === 'none' ? (
        <View className="flex-row gap-2">
          <Button title="Add money" variant="ghost" className="min-h-[44px] flex-1" onPress={() => setMode('money')} />
          <Button title="Update value" variant="ghost" className="min-h-[44px] flex-1" onPress={() => setMode('value')} />
        </View>
      ) : (
        <View>
          <TextField
            label={mode === 'money' ? 'Amount put in today' : 'Value today (what your app or passbook shows)'}
            prefix="₹"
            keyboardType="decimal-pad"
            value={amount}
            onChangeText={setAmount}
            error={error}
            autoFocus
          />
          <View className="flex-row gap-2">
            <Button title="Cancel" variant="secondary" className="flex-1" onPress={() => setMode('none')} />
            <Button title="Save" className="flex-1" loading={addMoney.isPending || setValue.isPending} onPress={submit} />
          </View>
        </View>
      )}
    </Card>
  );
}

function PlanForm({ onDone }: { onDone: () => void }) {
  const toast = useToast();
  const create = useSavingsMutation(api.savings.create);
  const [name, setName] = useState('');
  const [kind, setKind] = useState<PlanKind>('sip');
  const [provider, setProvider] = useState('');
  const [regular, setRegular] = useState<'none' | 'monthly' | 'yearly'>('monthly');
  const [amount, setAmount] = useState('');
  const [day, setDay] = useState(5);
  const [month, setMonth] = useState(1);
  const [opening, setOpening] = useState('');
  const [cover, setCover] = useState('');
  const [error, setError] = useState<string | null>(null);

  const submit = () => {
    const paise = regular === 'none' ? null : parseRupees(amount);
    const openingPaise = opening.trim() ? parseRupees(opening) : 0;
    const coverPaise = cover.trim() ? parseRupees(cover) : null;
    if (!name.trim()) return setError('Give it a name');
    if (regular !== 'none' && paise === null) return setError('How much each time?');
    if (openingPaise === null || (cover.trim() && coverPaise === null)) return setError('Check the amounts');
    setError(null);
    create.mutate(
      {
        name: name.trim(),
        kind,
        provider: provider.trim() || null,
        amount_paise: paise,
        frequency: regular === 'none' ? null : regular,
        due_day: regular === 'none' ? null : day,
        due_month: regular === 'yearly' ? month : null,
        opening_paise: openingPaise,
        cover_paise: coverPaise,
      },
      {
        onSuccess: () => {
          toast({ message: `Added ${name.trim()}`, tone: 'success' });
          onDone();
        },
        onError: (err) => setError(errorMessage(err)),
      },
    );
  };

  return (
    <Card>
      <Text className="mb-3 text-lg font-bold text-ink">New savings plan</Text>
      <Text className="mb-2 text-sm font-medium text-muted">Type</Text>
      <View className="mb-4 flex-row flex-wrap gap-2">
        {PLAN_KINDS.map((k) => (
          <Chip key={k.value} label={`${k.emoji} ${k.label}`} selected={kind === k.value} onPress={() => setKind(k.value)} />
        ))}
      </View>
      <TextField label="Name" value={name} onChangeText={setName} placeholder="e.g. Nifty 50 index SIP" />
      <TextField label="With (optional)" value={provider} onChangeText={setProvider} placeholder="e.g. UTI, LIC, SBI, Zerodha" />
      <Text className="mb-2 text-sm font-medium text-muted">Regular payment</Text>
      <View className="mb-4">
        <Segmented<'none' | 'monthly' | 'yearly'>
          value={regular}
          onChange={setRegular}
          options={[
            { value: 'monthly', label: 'Monthly' },
            { value: 'yearly', label: 'Yearly' },
            { value: 'none', label: 'No' },
          ]}
        />
      </View>
      {regular !== 'none' && (
        <>
          <TextField label="Amount each time" prefix="₹" keyboardType="decimal-pad" value={amount} onChangeText={setAmount} placeholder="5,000" />
          {regular === 'yearly' && (
            <View className="mb-4 flex-row flex-wrap gap-2">
              {MONTHS.map((m, i) => (
                <Chip key={m} label={m} selected={month === i + 1} onPress={() => setMonth(i + 1)} />
              ))}
            </View>
          )}
          <DayPicker label="On the" value={day} onChange={setDay} />
        </>
      )}
      <TextField
        label="Already put in (optional)"
        prefix="₹"
        keyboardType="decimal-pad"
        value={opening}
        onChangeText={setOpening}
        hint="Before you started tracking here"
      />
      {(kind === 'lic' || kind === 'other') && (
        <TextField label="Life cover (optional)" prefix="₹" keyboardType="decimal-pad" value={cover} onChangeText={setCover} />
      )}
      {error && <Text className="mb-3 text-[15px] text-danger">{error}</Text>}
      <View className="flex-row gap-2">
        <Button title="Cancel" variant="secondary" className="flex-1" onPress={onDone} />
        <Button title="Add plan" className="flex-1" loading={create.isPending} onPress={submit} />
      </View>
    </Card>
  );
}
