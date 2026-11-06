import { Trash2 } from 'lucide-react-native';
import { useState } from 'react';
import { View } from 'react-native';

import { useCategories, useCreateCommitment, useRemoveBill } from '@/api/queries';
import type { Commitments } from '@/api/types';
import { DayPicker } from '@/components/DayPicker';
import { PressableScale, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Badge, Button, Card, Chip, ProgressBar, Segmented, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { formatShortDate } from '@/lib/dates';
import { formatINR, parseRupees } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

import { MONTHS, emiLine, emiProgress, insuranceLine, lastEmiDate, nextYearly } from './present';

const rupees = (p: number) => formatINR(p, { decimals: 0 });

function useRemove() {
  const remove = useRemoveBill();
  const toast = useToast();
  return (id: string, name: string) =>
    remove.mutate(id, {
      onSuccess: () => toast({ message: `Removed ${name}. Past payments are kept.` }),
      onError: (err) => toast({ message: errorMessage(err), tone: 'error' }),
    });
}

function RemoveButton({ label, onPress }: { label: string; onPress: () => void }) {
  const { colors } = useTheme();
  return (
    <PressableScale scaleTo={0.8} hitSlop={12} accessibilityRole="button" accessibilityLabel={`Remove ${label}`} onPress={onPress}>
      <Trash2 size={18} color={colors.muted} />
    </PressableScale>
  );
}

// ---------------- EMIs ----------------

export function EmiSection({ data, today }: { data: Commitments; today: string }) {
  const [adding, setAdding] = useState(false);
  const remove = useRemove();
  const t = data.totals;
  return (
    <View className="gap-3">
      {data.emis.length > 0 && (
        <Card className="bg-accent-soft">
          <Text className="text-sm font-semibold text-muted">EMIs each month</Text>
          <Text className="text-3xl font-bold text-ink">{rupees(t.emi_monthly_paise)}</Text>
          <Text className="mt-1 text-sm text-ink">
            {rupees(t.emi_left_paise)} left to pay
            {t.debt_free_on ? ` · loan-free by ${formatShortDate(t.debt_free_on, Number(today.slice(0, 4)))}` : ''}
          </Text>
        </Card>
      )}
      {adding ? <EmiForm today={today} onDone={() => setAdding(false)} /> : <Button title="Add an EMI" onPress={() => setAdding(true)} />}
      {data.emis.map((e, i) => {
        const progress = emiProgress(e);
        return (
          <Reveal key={e.id} order={i}>
            <Card className="gap-2">
              <View className="flex-row items-start gap-2">
                <View className="flex-1">
                  <Text className="text-base font-bold text-ink">{e.name}</Text>
                  <Text className="text-sm text-muted">
                    {rupees(e.amount_paise)} a month{e.provider ? ` · ${e.provider}` : ''}
                    {e.loan_amount_paise ? ` · ${rupees(e.loan_amount_paise)} loan` : ''}
                  </Text>
                </View>
                {e.is_synthetic && <Badge label="Demo" tone="warn" />}
                <RemoveButton label={e.name} onPress={() => remove(e.id, e.name)} />
              </View>
              {progress !== null && (
                <>
                  <ProgressBar value={progress} />
                  <Text className="text-xs font-semibold text-muted">
                    {e.done} of {e.total} done
                  </Text>
                </>
              )}
              <Text className="text-sm text-ink">{emiLine(e)}</Text>
            </Card>
          </Reveal>
        );
      })}
      {data.emis.length === 0 && !adding && (
        <Text className="px-2 text-center text-sm leading-5 text-muted">
          Phone, bike or education loan? Add its EMI. It&apos;s kept aside like a bill, and you&apos;ll see what&apos;s left
          to pay.
        </Text>
      )}
    </View>
  );
}

function EmiForm({ today, onDone }: { today: string; onDone: () => void }) {
  const categories = useCategories();
  const create = useCreateCommitment();
  const toast = useToast();
  const [name, setName] = useState('');
  const [lender, setLender] = useState('');
  const [amount, setAmount] = useState('');
  const [day, setDay] = useState(5);
  const [left, setLeft] = useState('');
  const [total, setTotal] = useState('');
  const [loan, setLoan] = useState('');
  const [error, setError] = useState<string | null>(null);

  const submit = () => {
    const paise = parseRupees(amount);
    const n = Number(left);
    const tot = total.trim() ? Number(total) : null;
    const loanPaise = loan.trim() ? parseRupees(loan) : null;
    const category = categories.data?.find((c) => c.name === 'Bills & subscriptions');
    if (!name.trim() || paise === null) return setError('Give it a name and the EMI amount');
    if (!Number.isInteger(n) || n < 1 || n > 600) return setError('How many EMIs are left? (1–600)');
    if (tot !== null && (!Number.isInteger(tot) || tot < n || tot > 600)) return setError('Total EMIs must be at least the EMIs left');
    if (loan.trim() && loanPaise === null) return setError('Check the loan amount');
    if (!category) return setError('Categories are still loading');
    setError(null);
    create.mutate(
      {
        name: name.trim(),
        amount_paise: paise,
        category_id: category.id,
        due_day: day,
        bill_type: 'emi',
        provider: lender.trim() || null,
        end_date: lastEmiDate(today, day, n),
        emi_total: tot,
        loan_amount_paise: loanPaise,
      },
      {
        onSuccess: () => {
          toast({ message: `Added ${name.trim()}. It's kept aside each month.`, tone: 'success' });
          onDone();
        },
        onError: (err) => setError(errorMessage(err)),
      },
    );
  };

  return (
    <Card>
      <Text className="mb-3 text-lg font-bold text-ink">New EMI</Text>
      <TextField label="Loan" value={name} onChangeText={setName} placeholder="e.g. Phone EMI" />
      <TextField label="Lender (optional)" value={lender} onChangeText={setLender} placeholder="e.g. Bajaj Finserv" />
      <TextField label="EMI" prefix="₹" keyboardType="decimal-pad" value={amount} onChangeText={setAmount} placeholder="4,500" />
      <DayPicker label="Paid on the" value={day} onChange={setDay} />
      <TextField
        label="EMIs left"
        keyboardType="number-pad"
        value={left}
        onChangeText={setLeft}
        placeholder="e.g. 18"
        hint={Number(left) >= 1 ? `Last EMI on ${formatShortDate(lastEmiDate(today, day, Number(left)), 0)}` : 'Including this month’s, if not paid yet'}
      />
      <TextField label="Total EMIs in the loan (optional)" keyboardType="number-pad" value={total} onChangeText={setTotal} placeholder="e.g. 24" />
      <TextField label="Loan amount (optional)" prefix="₹" keyboardType="decimal-pad" value={loan} onChangeText={setLoan} />
      {error && <Text className="mb-3 text-[15px] text-danger">{error}</Text>}
      <View className="flex-row gap-2">
        <Button title="Cancel" variant="secondary" className="flex-1" onPress={onDone} />
        <Button title="Add EMI" className="flex-1" loading={create.isPending} onPress={submit} />
      </View>
    </Card>
  );
}

// ---------------- Insurance ----------------

export function InsuranceSection({ data, today }: { data: Commitments; today: string }) {
  const [adding, setAdding] = useState(false);
  const remove = useRemove();
  const t = data.totals;
  return (
    <View className="gap-3">
      {data.insurance.length > 0 && (
        <Card className="bg-accent-soft">
          <Text className="text-sm font-semibold text-muted">Total cover</Text>
          <Text className="text-3xl font-bold text-ink">{rupees(t.cover_paise)}</Text>
          <Text className="mt-1 text-sm text-ink">
            Premiums {rupees(t.insurance_yearly_paise)} a year (about {rupees(t.insurance_monthly_paise)} a month)
          </Text>
        </Card>
      )}
      {adding ? (
        <InsuranceForm today={today} onDone={() => setAdding(false)} />
      ) : (
        <Button title="Add a policy" onPress={() => setAdding(true)} />
      )}
      {data.insurance.map((p, i) => (
        <Reveal key={p.id} order={i}>
          <Card className="gap-1">
            <View className="flex-row items-start gap-2">
              <View className="flex-1">
                <Text className="text-base font-bold text-ink">{p.name}</Text>
                {p.provider && <Text className="text-sm text-muted">{p.provider}</Text>}
              </View>
              {p.is_synthetic && <Badge label="Demo" tone="warn" />}
              <RemoveButton label={p.name} onPress={() => remove(p.id, p.name)} />
            </View>
            {p.cover_paise !== null && (
              <Text className="text-sm font-semibold text-ink">🛡️ {rupees(p.cover_paise)} cover</Text>
            )}
            <Text className="text-sm text-muted">{insuranceLine(p)}</Text>
          </Card>
        </Reveal>
      ))}
      {data.insurance.length === 0 && !adding && (
        <Text className="px-2 text-center text-sm leading-5 text-muted">
          Add your health or term policies to see your total cover and get a reminder before each renewal.
        </Text>
      )}
    </View>
  );
}

function InsuranceForm({ today, onDone }: { today: string; onDone: () => void }) {
  const categories = useCategories();
  const create = useCreateCommitment();
  const toast = useToast();
  const [name, setName] = useState('');
  const [insurer, setInsurer] = useState('');
  const [cover, setCover] = useState('');
  const [premium, setPremium] = useState('');
  const [frequency, setFrequency] = useState<'yearly' | 'monthly'>('yearly');
  const [day, setDay] = useState(1);
  const [month, setMonth] = useState(Number(today.slice(5, 7)));
  const [error, setError] = useState<string | null>(null);

  const submit = () => {
    const premiumPaise = parseRupees(premium);
    const coverPaise = cover.trim() ? parseRupees(cover) : null;
    const category = categories.data?.find((c) => c.name === 'Healthcare');
    if (!name.trim() || premiumPaise === null) return setError('Give it a name and the premium');
    if (cover.trim() && coverPaise === null) return setError('Check the cover amount');
    if (!category) return setError('Categories are still loading');
    setError(null);
    create.mutate(
      {
        name: name.trim(),
        amount_paise: premiumPaise,
        category_id: category.id,
        frequency,
        due_day: day,
        due_month: frequency === 'yearly' ? month : null,
        bill_type: 'insurance',
        provider: insurer.trim() || null,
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
      <Text className="mb-3 text-lg font-bold text-ink">New policy</Text>
      <TextField label="Policy" value={name} onChangeText={setName} placeholder="e.g. Family health floater" />
      <TextField label="Insurer (optional)" value={insurer} onChangeText={setInsurer} placeholder="e.g. Star Health" />
      <TextField label="Cover (sum insured)" prefix="₹" keyboardType="decimal-pad" value={cover} onChangeText={setCover} placeholder="5,00,000" />
      <TextField label="Premium" prefix="₹" keyboardType="decimal-pad" value={premium} onChangeText={setPremium} placeholder="18,000" />
      <View className="mb-4">
        <Segmented<'yearly' | 'monthly'>
          value={frequency}
          onChange={setFrequency}
          options={[
            { value: 'yearly', label: 'Every year' },
            { value: 'monthly', label: 'Every month' },
          ]}
        />
      </View>
      {frequency === 'yearly' && (
        <>
          <Text className="mb-2 text-sm font-medium text-muted">Renews in</Text>
          <View className="mb-4 flex-row flex-wrap gap-2">
            {MONTHS.map((m, i) => (
              <Chip key={m} label={m} selected={month === i + 1} onPress={() => setMonth(i + 1)} />
            ))}
          </View>
        </>
      )}
      <DayPicker label={frequency === 'yearly' ? 'On the' : 'Paid on the'} value={day} onChange={setDay} />
      {frequency === 'yearly' && (
        <Text className="-mt-2 mb-3 text-xs text-faint">Next renewal: {formatShortDate(nextYearly(today, day, month), 0)}</Text>
      )}
      {error && <Text className="mb-3 text-[15px] text-danger">{error}</Text>}
      <View className="flex-row gap-2">
        <Button title="Cancel" variant="secondary" className="flex-1" onPress={onDone} />
        <Button title="Add policy" className="flex-1" loading={create.isPending} onPress={submit} />
      </View>
    </Card>
  );
}
