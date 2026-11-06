/**
 * Small design-system primitives. Touch targets are ≥ 48 dp for one-handed use; colours come
 * from theme tokens so dark (default) and light both work.
 */
import { useEffect } from 'react';
import {
  ActivityIndicator,
  Pressable,
  Text,
  TextInput,
  View,
  type PressableProps,
  type TextInputProps,
  type ViewProps,
} from 'react-native';
import Animated, { Easing, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';

import { useTheme } from '@/theme/ThemeProvider';

export function Card({ className = '', ...props }: ViewProps & { className?: string }) {
  return <View className={`rounded-2xl border border-line bg-surface p-4 ${className}`} {...props} />;
}

export function SectionTitle({ children, action }: { children: string; action?: React.ReactNode }) {
  return (
    <View className="mb-2 mt-6 flex-row items-center justify-between">
      <Text className="text-xs font-semibold uppercase tracking-widest text-muted">{children}</Text>
      {action}
    </View>
  );
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
const buttonClass: Record<ButtonVariant, string> = {
  primary: 'bg-accent',
  secondary: 'bg-raised border border-line',
  ghost: 'bg-transparent',
  danger: 'bg-danger/15 border border-danger/50',
};
const buttonText: Record<ButtonVariant, string> = {
  primary: 'text-on-accent',
  secondary: 'text-ink',
  ghost: 'text-accent',
  danger: 'text-danger',
};

export function Button({
  title,
  variant = 'primary',
  loading = false,
  disabled,
  icon,
  className = '',
  ...props
}: PressableProps & {
  title: string;
  variant?: ButtonVariant;
  loading?: boolean;
  icon?: React.ReactNode;
  className?: string;
}) {
  const { colors } = useTheme();
  const inactive = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!inactive, busy: loading }}
      disabled={inactive}
      className={`min-h-[52px] flex-row items-center justify-center gap-2 rounded-xl px-5 active:opacity-80 ${buttonClass[variant]} ${inactive ? 'opacity-50' : ''} ${className}`}
      {...props}>
      {loading ? (
        <ActivityIndicator color={variant === 'primary' ? colors['on-accent'] : colors.ink} />
      ) : (
        icon
      )}
      <Text className={`text-base font-semibold ${buttonText[variant]}`}>{title}</Text>
    </Pressable>
  );
}

export type TextInputRef = React.ComponentRef<typeof TextInput>;

type FieldProps = TextInputProps & {
  ref?: React.Ref<TextInputRef>;
  label?: string;
  error?: string | null;
  prefix?: string;
  hint?: string;
  big?: boolean;
};

/** React 19: `ref` is a normal prop, no forwardRef needed. */
export function TextField({ ref, label, error, prefix, hint, big = false, ...props }: FieldProps) {
  const { colors } = useTheme();
  return (
    <View className="mb-4">
      {label && <Text className="mb-1.5 text-sm font-medium text-muted">{label}</Text>}
      <View
        className={`flex-row items-center rounded-xl border bg-raised px-4 ${
          error ? 'border-danger' : 'border-line'
        } ${big ? 'min-h-[72px]' : 'min-h-[52px]'}`}>
        {prefix && (
          <Text className={`mr-1 text-muted ${big ? 'text-4xl font-semibold' : 'text-base'}`}>
            {prefix}
          </Text>
        )}
        <TextInput
          ref={ref}
          placeholderTextColor={colors.faint}
          selectionColor={colors.accent}
          // min-w-0: on web an <input> refuses to shrink below its built-in width, which made the
          // big amount field push the whole screen sideways.
          className={`min-w-0 flex-1 text-ink ${big ? 'text-4xl font-semibold' : 'text-base'}`}
          accessibilityLabel={label}
          {...props}
        />
      </View>
      {error ? (
        <Text className="mt-1 text-sm text-danger">{error}</Text>
      ) : hint ? (
        <Text className="mt-1 text-sm text-faint">{hint}</Text>
      ) : null}
    </View>
  );
}

export function Chip({
  label,
  selected = false,
  icon,
  onPress,
  className = '',
}: {
  label: string;
  selected?: boolean;
  icon?: React.ReactNode;
  onPress?: () => void;
  className?: string;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected }}
      onPress={onPress}
      className={`min-h-[44px] flex-row items-center gap-1.5 rounded-full border px-4 active:opacity-80 ${
        selected ? 'border-accent bg-accent/15' : 'border-line bg-raised'
      } ${className}`}>
      {icon}
      <Text className={`text-sm font-medium ${selected ? 'text-accent' : 'text-ink'}`}>{label}</Text>
    </Pressable>
  );
}

export function Badge({ label, tone = 'neutral' }: { label: string; tone?: 'neutral' | 'warn' | 'danger' | 'ok' }) {
  const cls = {
    neutral: 'bg-raised border-line text-muted',
    warn: 'bg-warn/15 border-warn/50 text-warn',
    danger: 'bg-danger/15 border-danger/50 text-danger',
    ok: 'bg-ok/15 border-ok/50 text-ok',
  }[tone];
  const [bg, border, text] = cls.split(' ');
  return (
    <View className={`self-start rounded-full border px-2 py-0.5 ${bg} ${border}`}>
      <Text className={`text-[11px] font-semibold ${text}`}>{label}</Text>
    </View>
  );
}

/** Shown wherever synthetic data is visible. */
export function DemoBadge() {
  return <Badge label="Demo data" tone="warn" />;
}

export function ProgressBar({ value, tone = 'accent' }: { value: number; tone?: 'accent' | 'warn' | 'danger' }) {
  const { colors } = useTheme();
  const pct = Math.max(0, Math.min(1, value)) * 100;
  // Grows from empty on first show and glides to new values (instant with "Reduce motion").
  const width = useSharedValue(0);
  useEffect(() => {
    width.set(withTiming(pct, { duration: 700, easing: Easing.out(Easing.cubic) }));
  }, [pct, width]);
  const fill = useAnimatedStyle(() => ({ width: `${width.value}%` }));
  return (
    <View
      className="h-2 overflow-hidden rounded-full bg-raised"
      accessibilityRole="progressbar"
      accessibilityValue={{ min: 0, max: 100, now: Math.round(pct) }}>
      <Animated.View style={[{ height: '100%', borderRadius: 999, backgroundColor: colors[tone] }, fill]} />
    </View>
  );
}

export function Segmented<T extends string>({
  options,
  value,
  onChange,
}: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <View className="flex-row rounded-xl border border-line bg-raised p-1">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <Pressable
            key={o.value}
            accessibilityRole="button"
            accessibilityState={{ selected: active }}
            onPress={() => onChange(o.value)}
            className={`min-h-[44px] flex-1 items-center justify-center rounded-lg ${active ? 'bg-surface' : ''}`}>
            <Text className={`text-sm font-semibold ${active ? 'text-ink' : 'text-muted'}`}>{o.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

export function ListRow({
  title,
  subtitle,
  left,
  right,
  onPress,
  disabled,
}: {
  title: string;
  subtitle?: string;
  left?: React.ReactNode;
  right?: React.ReactNode;
  onPress?: () => void;
  disabled?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole={onPress ? 'button' : undefined}
      disabled={disabled || !onPress}
      onPress={onPress}
      className={`min-h-[60px] flex-row items-center gap-3 border-b border-line px-1 py-3 active:opacity-70 ${disabled ? 'opacity-50' : ''}`}>
      {left}
      <View className="flex-1">
        <Text className="text-base text-ink">{title}</Text>
        {subtitle && <Text className="mt-0.5 text-sm text-muted">{subtitle}</Text>}
      </View>
      {right}
    </Pressable>
  );
}
