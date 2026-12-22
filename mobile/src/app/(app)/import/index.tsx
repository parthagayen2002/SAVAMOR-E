import { router } from 'expo-router';
import { ChevronRight, FileSpreadsheet, MessageSquareText, ReceiptText } from 'lucide-react-native';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, View } from 'react-native';

import { useImports, useStartImport } from '@/api/queries';
import { Text } from '@/components/Text';
import { Button, Card, ListRow, SectionTitle, TextField } from '@/components/ui/primitives';
import { errorMessage } from '@/components/ui/states';
import { useToast } from '@/components/ui/Toast';
import { APP_NAME } from '@/constants/brand';
import {
  billPhotoSupported,
  pickBillPhoto,
  readBillPhoto,
  type BillPhotoSource,
  type ReadingStage,
} from '@/features/imports/billPhoto';
import { BILL_NO_TEXT, BILL_READ_FAILED, batchTitle, billStatus } from '@/features/imports/present';
import { formatShortDate, toISODate } from '@/lib/dates';
import { pickTextFile } from '@/lib/pickFile';
import { useTheme } from '@/theme/ThemeProvider';

/**
 * Paste bank SMS, pick a statement CSV or photograph a bill → review screen. The app never reads
 * the SMS inbox, and a bill photo is read on the phone: only its text is sent (D34).
 */
export default function ImportScreen() {
  const { colors } = useTheme();
  const toast = useToast();
  const start = useStartImport();
  const recent = useImports();
  const [sms, setSms] = useState('');
  const [reading, setReading] = useState<{ source: BillPhotoSource; stage: ReadingStage } | null>(null);
  const canScan = billPhotoSupported();

  const review = (input: Parameters<typeof start.mutate>[0]) =>
    start.mutate(input, {
      onSuccess: (batch) => router.push(`/import/${batch.id}`),
      onError: (e) => toast({ message: errorMessage(e), tone: 'error' }),
    });

  const pick = async () => {
    try {
      const file = await pickTextFile();
      if (file) review({ filename: file.name, content: file.content });
    } catch {
      toast({ message: "Couldn't read that file. Export the statement as CSV and try again.", tone: 'error' });
    }
  };

  // pickBillPhoto runs before the first await, inside the tap: browsers open the camera only then.
  const scan = async (source: BillPhotoSource) => {
    const photo = await pickBillPhoto(source);
    if (!photo) return;
    setReading({ source, stage: { stage: 'preparing', progress: 0 } });
    try {
      const text = await readBillPhoto(photo, (stage) => setReading({ source, stage }));
      if (text.trim()) review({ bill: text });
      else toast({ message: BILL_NO_TEXT, tone: 'error' });
    } catch {
      toast({ message: BILL_READ_FAILED, tone: 'error' });
    } finally {
      setReading(null);
    }
  };
  const busy = start.isPending || reading !== null;

  return (
    <KeyboardAvoidingView className="flex-1 bg-bg" behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <ScrollView contentContainerClassName="p-4 pb-16" keyboardShouldPersistTaps="handled">
        <Card className="gap-1">
          <View className="mb-1 flex-row items-center gap-2">
            <MessageSquareText size={20} color={colors.accent} />
            <Text className="text-lg font-bold text-ink">Paste bank SMS</Text>
          </View>
          <TextField
            value={sms}
            onChangeText={setSms}
            placeholder={'Sent Rs.250.00\nFrom HDFC Bank A/C *1234\nTo SWIGGY\nOn 05/11/26…'}
            multiline
            style={{ minHeight: 140, textAlignVertical: 'top', paddingTop: 12 }}
            accessibilityLabel="Bank SMS to import"
            hint="Copy one or more messages from your SMS app. Leave a blank line between messages."
          />
          <Button
            title={start.isPending ? 'Reading…' : 'Read messages'}
            disabled={!sms.trim() || busy}
            onPress={() => review({ sms })}
          />
          <Text className="mt-2 text-xs leading-4 text-faint">
            🔒 {APP_NAME} never reads your SMS inbox. Only what you paste is read, and nothing is saved until you
            confirm.
          </Text>
        </Card>

        <Card className="mt-4 gap-2">
          <View className="flex-row items-center gap-2">
            <FileSpreadsheet size={20} color={colors.accent} />
            <Text className="text-lg font-bold text-ink">Bank statement (CSV)</Text>
          </View>
          <Text className="text-sm leading-5 text-muted">
            Download your statement from net banking as CSV, then pick it here. Withdrawals become expenses; money in is
            left out.
          </Text>
          <Button variant="secondary" title="Pick a CSV file" onPress={pick} disabled={busy} />
        </Card>

        {canScan && (
          <Card className="mt-4 gap-2">
            <View className="flex-row items-center gap-2">
              <ReceiptText size={20} color={colors.accent} />
              <Text className="text-lg font-bold text-ink">Photo of a bill</Text>
            </View>
            <Text className="text-sm leading-5 text-muted">
              Take a photo of a shop or restaurant bill. Its total, shop and date become one expense you check before
              importing.
            </Text>
            <View className="flex-row gap-2">
              <Button
                variant="secondary"
                title="Take a photo"
                className="flex-1"
                loading={reading?.source === 'camera'}
                disabled={busy}
                onPress={() => scan('camera')}
              />
              <Button
                variant="secondary"
                title="Choose a photo"
                className="flex-1"
                loading={reading?.source === 'gallery'}
                disabled={busy}
                onPress={() => scan('gallery')}
              />
            </View>
            {reading && <Text className="text-center text-sm text-muted">{billStatus(reading.stage)}</Text>}
            <Text className="mt-2 text-xs leading-4 text-faint">
              🔒 The photo is read on your phone and is never uploaded or kept. The first time, the phone downloads the
              reader (about 7 MB).
            </Text>
          </Card>
        )}

        {(recent.data?.length ?? 0) > 0 && (
          <>
            <SectionTitle>Recent imports</SectionTitle>
            <Card className="py-1">
              {recent.data!.map((b) => (
                <ListRow
                  key={b.id}
                  title={batchTitle(b)}
                  subtitle={`${formatShortDate(toISODate(new Date(b.created_at)))} · ${b.counts.imported ?? 0} imported${
                    b.status === 'open' ? ` · ${b.counts.ready ?? 0} waiting` : ''
                  }`}
                  right={<ChevronRight size={18} color={colors.faint} />}
                  onPress={() => router.push(`/import/${b.id}`)}
                />
              ))}
            </Card>
          </>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
