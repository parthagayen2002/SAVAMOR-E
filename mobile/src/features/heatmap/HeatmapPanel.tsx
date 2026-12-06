import { ChevronLeft, ChevronRight } from 'lucide-react-native';
import { useEffect, useRef, useState } from 'react';
import { Pressable, View, type LayoutChangeEvent } from 'react-native';
import Animated, {
  ZoomIn,
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withSequence,
  withTiming,
} from 'react-native-reanimated';

import { useHourHeatmap, useSpendCalendar } from '@/api/queries';
import type { HourHeatmap, SpendCalendar } from '@/api/types';
import { Pop, PressableScale, Reveal } from '@/components/motion';
import { Text } from '@/components/Text';
import { Card, Chip, SectionTitle, Segmented } from '@/components/ui/primitives';
import { ErrorState, Skeleton } from '@/components/ui/states';
import { formatINR } from '@/lib/money';
import { useTheme } from '@/theme/ThemeProvider';

import {
  FACES,
  type FaceKeyEntry,
  WEEKDAYS_LETTER,
  calendarWeeks,
  cellAt,
  cellLabel,
  cellMap,
  cycleTitle,
  dayLabel,
  dayNumber,
  faceLevel,
  faceKey,
  faceWords,
  hourShort,
  legendRanges,
  levelOf,
  thresholds,
} from './present';

type View_ = 'days' | 'hours';
const rupees = (p: number) => formatINR(p, { decimals: 0 });

/** Insights → Heatmap: a calendar of the cycle, and when in the week you spend. */
export function HeatmapPanel() {
  const [view, setView] = useState<View_>('days');
  return (
    <View>
      <View className="mt-4">
        <Segmented<View_>
          value={view}
          onChange={setView}
          options={[
            { value: 'days', label: 'Days' },
            { value: 'hours', label: 'Hours' },
          ]}
        />
      </View>
      {view === 'days' ? <DaysView /> : <HoursView />}
    </View>
  );
}

function Legend({ ranges }: { ranges: string[] }) {
  const { heat } = useTheme();
  return (
    <View className="mt-3" accessible accessibilityLabel={`Colour key: ${ranges.join(', ')}`}>
      <View className="flex-row items-center gap-1">
        <Text className="mr-1 text-xs text-muted">Less</Text>
        {heat.map((c, i) => (
          <View key={i} className="h-4 w-6 rounded border-2 border-outline" style={{ backgroundColor: c }} />
        ))}
        <Text className="ml-1 text-xs text-muted">More</Text>
      </View>
      {ranges.length > 1 && <Text className="mt-1 text-xs leading-4 text-faint">{ranges.slice(1).join(' · ')}</Text>}
    </View>
  );
}

/**
 * The Days key: the faces from least to most, then what each one means in rupees. Screen readers
 * hear the meanings in words, not the emoji names.
 */
function FaceLegend({ entries, dailyBudget }: { entries: FaceKeyEntry[]; dailyBudget: number | null | undefined }) {
  const budgetLine = dailyBudget != null ? `Daily budget after bills: ${rupees(dailyBudget)}` : null;
  const spoken = entries.map((e) => (e.words ? `${e.words}: ${e.range}` : e.range)).join(', ');
  // The faces a day can get: only 😎 and 😱 when bills leave no daily budget.
  const faces = entries.length > 1 ? entries.map((e) => FACES[e.level]) : FACES;
  return (
    <View className="mt-3" accessible accessibilityLabel={`Face key: ${spoken}.${budgetLine ? ` ${budgetLine}.` : ''}`}>
      <View className="flex-row items-center gap-1">
        <Text className="mr-1 text-xs text-muted">Less</Text>
        {faces.map((f) => (
          <Text key={f} allowFontScaling={false} style={{ fontSize: 16, lineHeight: 20 }}>
            {f}
          </Text>
        ))}
        <Text className="ml-1 text-xs text-muted">More</Text>
      </View>
      {entries.length > 1 && (
        <Text className="mt-1 text-xs leading-4 text-faint">
          {entries
            .slice(1)
            .map((e) => `${FACES[e.level]} ${e.range}`)
            .join(' · ')}
        </Text>
      )}
      {budgetLine && <Text className="mt-1 text-xs leading-4 text-faint">{budgetLine}</Text>}
    </View>
  );
}

/**
 * A day's face: pops in one after another (capped like Reveal's stagger), today's floats, a tapped
 * one wiggles (all still with Reduce motion). The pop-in and the float sit on separate views so
 * the entering animation never fights the float's transform.
 */
function Face({ emoji, order, float, picked, tap }: { emoji: string; order: number; float: boolean; picked: boolean; tap: number }) {
  const y = useSharedValue(0);
  useEffect(() => {
    y.set(float ? withRepeat(withSequence(withTiming(-3, { duration: 900 }), withTiming(0, { duration: 900 })), -1) : 0);
  }, [float, y]);
  const style = useAnimatedStyle(() => ({ transform: [{ translateY: y.value }] }));
  return (
    <Animated.View
      entering={ZoomIn.springify().damping(12).delay(Math.min(order, 31) * 18)}
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants">
      <Animated.View style={style}>
        <Pop trigger={tap} only={picked} wiggle>
          <Text allowFontScaling={false} style={{ fontSize: 16, lineHeight: 20 }}>
            {emoji}
          </Text>
        </Pop>
      </Animated.View>
    </Animated.View>
  );
}

// ---------------- Days: calendar of a cycle ----------------

function DaysView() {
  const { colors } = useTheme();
  const [offset, setOffset] = useState(0);
  const cal = useSpendCalendar(offset);
  return (
    <View>
      <View className="mt-4 flex-row items-center justify-between">
        <PressableScale
          scaleTo={0.85}
          hitSlop={12}
          disabled={offset <= -24}
          onPress={() => setOffset((o) => o - 1)}
          accessibilityRole="button"
          accessibilityLabel="Previous cycle"
          className={`h-11 w-11 items-center justify-center rounded-full border-2 border-outline bg-surface ${offset <= -24 ? 'opacity-30' : ''}`}>
          <ChevronLeft size={20} color={colors.ink} />
        </PressableScale>
        <Text className="text-base font-bold text-ink">
          {cal.data ? cycleTitle(cal.data.cycle_start, cal.data.cycle_end) : ' '}
        </Text>
        <PressableScale
          scaleTo={0.85}
          hitSlop={12}
          disabled={offset >= 0}
          onPress={() => setOffset((o) => o + 1)}
          accessibilityRole="button"
          accessibilityLabel="Next cycle"
          className={`h-11 w-11 items-center justify-center rounded-full border-2 border-outline bg-surface ${offset >= 0 ? 'opacity-30' : ''}`}>
          <ChevronRight size={20} color={colors.ink} />
        </PressableScale>
      </View>
      {cal.isPending ? (
        <View className="mt-3">
          <Skeleton height={300} />
        </View>
      ) : cal.error ? (
        <ErrorState error={cal.error} onRetry={cal.refetch} />
      ) : (
        <Calendar data={cal.data} />
      )}
    </View>
  );
}

function Calendar({ data }: { data: SpendCalendar }) {
  const { colors } = useTheme();
  const [picked, setPicked] = useState<string | null>(null);
  // Counts taps, so tapping today (already shown before any tap) still wiggles its face.
  const [tap, setTap] = useState(0);
  const cuts = thresholds(data.days.filter((d) => !d.future).map((d) => d.total_paise));
  const weeks = calendarWeeks(data.days);
  const selected = data.days.find((d) => d.date === (picked ?? data.today)) ?? data.days.find((d) => !d.future);

  return (
    <Reveal order={0}>
      <Card className="mt-3">
        <View className="mb-1 flex-row gap-1.5">
          {WEEKDAYS_LETTER.map((w, i) => (
            <Text key={i} className="flex-1 text-center text-xs font-bold text-muted">
              {w}
            </Text>
          ))}
        </View>
        <View className="gap-1.5">
          {weeks.map((week, wi) => (
            <View key={wi} className="flex-row gap-1.5">
              {week.map((day, di) => {
                if (!day) return <View key={di} className="aspect-square flex-1" />;
                const level = day.future ? 0 : faceLevel(day.total_paise, data.daily_budget_paise, cuts);
                const words = level > 0 ? faceWords(level, data.daily_budget_paise) : null;
                const isToday = day.date === data.today;
                const isPicked = selected?.date === day.date;
                return (
                  <Pressable
                    key={di}
                    onPress={() => {
                      setPicked(day.date);
                      setTap((t) => t + 1);
                    }}
                    accessibilityRole="button"
                    accessibilityLabel={words ? `${dayLabel(day)}, ${words}` : dayLabel(day)}
                    accessibilityState={{ selected: isPicked }}
                    className={`aspect-square flex-1 items-center justify-center rounded-lg ${day.future ? 'border-2 border-dashed border-line' : 'border-outline'}`}
                    style={{
                      borderWidth: day.future ? 2 : isPicked ? 3.5 : isToday ? 3 : 2,
                      borderColor: day.future ? colors.line : colors.outline,
                    }}>
                    <Text
                      className={`text-[10px] leading-3 ${day.future ? 'font-semibold text-faint' : isToday ? 'font-bold text-muted' : 'font-semibold text-muted'}`}>
                      {dayNumber(day.date)}
                    </Text>
                    {!day.future && (
                      <Face emoji={FACES[level]} order={wi * 7 + di} float={isToday} picked={isPicked} tap={tap} />
                    )}
                  </Pressable>
                );
              })}
            </View>
          ))}
        </View>
        <FaceLegend entries={faceKey(data.daily_budget_paise, cuts, data.max_day_paise)} dailyBudget={data.daily_budget_paise} />
        {selected && (
          <Text className="mt-3 text-[15px] font-semibold text-ink" accessibilityLiveRegion="polite">
            {dayLabel(selected)}
          </Text>
        )}
      </Card>

      <View className="mt-3 flex-row gap-2">
        <Stat emoji="🎉" value={String(data.no_spend_days)} label={data.no_spend_days === 1 ? 'no-spend day' : 'no-spend days'} />
        <Stat emoji="💸" value={rupees(data.total_paise)} label="day-to-day" />
        <Stat
          emoji="📌"
          value={data.biggest_day ? rupees(data.biggest_paise) : '—'}
          label={data.biggest_day ? `biggest · ${dayNumber(data.biggest_day)}th` : 'biggest day'}
        />
      </View>
      <Text className="mt-2 text-center text-xs text-faint">{data.note}</Text>
    </Reveal>
  );
}

function Stat({ emoji, value, label }: { emoji: string; value: string; label: string }) {
  return (
    <View className="flex-1 items-center rounded-2xl border-2 border-outline bg-surface px-1 py-2" accessible accessibilityLabel={`${value} ${label}`}>
      <Text allowFontScaling={false} style={{ fontSize: 18 }} accessibilityElementsHidden>
        {emoji}
      </Text>
      <Text className="text-base font-bold text-ink" numberOfLines={1} adjustsFontSizeToFit>
        {value}
      </Text>
      <Text className="text-xs text-muted" numberOfLines={1}>
        {label}
      </Text>
    </View>
  );
}

// ---------------- Hours: weekday × hour ----------------

const WEEK_OPTIONS = [4, 8, 12];

function HoursView() {
  const [weeks, setWeeks] = useState(8);
  const hm = useHourHeatmap(weeks);
  return (
    <View>
      <View className="mt-4 flex-row flex-wrap gap-2">
        {WEEK_OPTIONS.map((w) => (
          <Chip key={w} label={`Last ${w} weeks`} selected={weeks === w} onPress={() => setWeeks(w)} />
        ))}
      </View>
      {hm.isPending ? (
        <View className="mt-3">
          <Skeleton height={260} />
        </View>
      ) : hm.error ? (
        <ErrorState error={hm.error} onRetry={hm.refetch} />
      ) : (
        <HourGrid data={hm.data} />
      )}
    </View>
  );
}

const LABEL_W = 18;

function HourGrid({ data }: { data: HourHeatmap }) {
  const { heat, colors, alpha } = useTheme();
  const [size, setSize] = useState({ w: 0, h: 0 });
  const gridRef = useRef<React.ComponentRef<typeof View>>(null);
  const [picked, setPicked] = useState<{ weekday: number; hour: number } | null>(null);
  const map = cellMap(data.cells);
  const cuts = thresholds(data.cells.map((c) => c.total_paise));
  const focus = picked ?? (data.peak ? { weekday: data.peak.weekday, hour: data.peak.hour } : null);
  const onLayout = (e: LayoutChangeEvent) => setSize({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height });
  const cellW = size.w / 24;

  return (
    <Reveal order={0}>
      <Card className="mt-3">
        <Text className="text-[15px] leading-5 text-ink">{data.headline}</Text>
        <View className="mt-3 flex-row">
          <View style={{ width: LABEL_W }}>
            {WEEKDAYS_LETTER.map((w, i) => (
              <View key={i} style={{ height: cellW || 12 }} className="justify-center">
                <Text className="text-[10px] font-bold text-muted">{w}</Text>
              </View>
            ))}
          </View>
          <Pressable
            ref={gridRef}
            className="flex-1"
            onLayout={onLayout}
            onPress={(e) => {
              // Page coordinates work on phones and on web (locationX is missing on web).
              const { pageX, pageY } = e.nativeEvent;
              gridRef.current?.measure((_x, _y, w, h, left, top) => {
                const cell = cellAt(pageX - left, pageY - top, w, h);
                if (cell) setPicked(cell);
              });
            }}
            accessibilityRole="adjustable"
            accessibilityLabel={`Spending by weekday and hour. ${focus ? cellLabel(focus.weekday, focus.hour, map.get(`${focus.weekday}-${focus.hour}`)) : ''}`}>
            {cellW > 0 &&
              WEEKDAYS_LETTER.map((_, d) => (
                <View key={d} className="flex-row" style={{ height: cellW }}>
                  {Array.from({ length: 24 }, (_, h) => {
                    const cell = map.get(`${d}-${h}`);
                    const level = levelOf(cell?.total_paise ?? 0, cuts);
                    const on = focus?.weekday === d && focus.hour === h;
                    return (
                      <View key={h} style={{ width: cellW, height: cellW, padding: 1 }}>
                        <View
                          style={{
                            flex: 1,
                            borderRadius: 2,
                            backgroundColor: heat[level],
                            borderWidth: on ? 2 : 0,
                            borderColor: colors.outline,
                          }}
                        />
                      </View>
                    );
                  })}
                </View>
              ))}
          </Pressable>
        </View>
        <View className="flex-row" style={{ marginLeft: LABEL_W }}>
          {[0, 6, 12, 18].map((h) => (
            <Text key={h} className="text-[10px] text-muted" style={{ width: cellW * 6 }}>
              {hourShort(h)}
            </Text>
          ))}
        </View>
        <Legend ranges={legendRanges(cuts, data.max_cell_paise)} />
        {focus && (
          <Text className="mt-3 text-[15px] font-semibold text-ink" accessibilityLiveRegion="polite">
            {picked ? '' : '🔥 '}
            {cellLabel(focus.weekday, focus.hour, map.get(`${focus.weekday}-${focus.hour}`))}
          </Text>
        )}
        <Text className="mt-1 text-xs text-faint">Tap a square to see that hour.</Text>
      </Card>

      <SectionTitle>Part of the day</SectionTitle>
      <Card className="gap-3">
        {data.parts_of_day.map((p) => (
          <View key={p.key} accessible accessibilityLabel={`${p.label}, ${p.hours}: ${rupees(p.total_paise)}, ${Math.round(p.share * 100)}%`}>
            <View className="flex-row items-baseline justify-between">
              <Text className="text-[15px] font-semibold text-ink">
                {p.label} <Text className="text-xs text-muted">{p.hours}</Text>
              </Text>
              <Text className="text-sm text-ink">
                {rupees(p.total_paise)} · {Math.round(p.share * 100)}%
              </Text>
            </View>
            <View className="mt-1 h-3 overflow-hidden rounded-full" style={{ backgroundColor: alpha('outline', 0.08) }}>
              <View className="h-full rounded-full" style={{ width: `${Math.round(p.share * 100)}%`, backgroundColor: heat[3] }} />
            </View>
          </View>
        ))}
      </Card>
      <Text className="mt-2 text-center text-xs leading-4 text-faint">
        {data.counted} purchases with a time in the last {data.weeks} weeks
        {data.untimed ? ` (${data.untimed} saved without a time are left out)` : ''}. {data.note}
      </Text>
    </Reveal>
  );
}
