/**
 * Cartoon design-system primitives: thick outlines, hard "sticker" shadows, chunky rounded shapes.
 * Usability rules still apply: touch targets ≥ 48 dp, text contrast ≥ 4.5:1 (tested in
 * tokens.test.ts), and pressed states you can see (buttons sink into their shadow).
 */
import { Eye, EyeOff } from 'lucide-react-native';
import { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  TextInput,
  View,
  type PressableProps,
  type TextInputProps,
  type ViewProps,
} from 'react-native';
import Animated, { Easing, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';

import { Pop, PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { FONT } from '@/theme/fonts';
import { shape } from '@/theme/tokens';
import { useTheme } from '@/theme/ThemeProvider';

/** Pressed state as plain state, so styles stay plain objects next to NativeWind classNames. */
function usePressed(props: Pick<PressableProps, 'onPressIn' | 'onPressOut'>) {
  const [pressed, setPressed] = useState(false);
  return {
    pressed,
    handlers: {
      onPressIn: (e: Parameters<NonNullable<PressableProps['onPressIn']>>[0]) => {
        setPressed(true);
        props.onPressIn?.(e);
      },
      onPressOut: (e: Parameters<NonNullable<PressableProps['onPressOut']>>[0]) => {
        setPressed(false);
        props.onPressOut?.(e);
      },
    },
  };
}

/** Outlined card with a hard shadow. `flat` drops the shadow (cards inside cards, lists). */
export function Card({ className = '', style, flat = false, ...props }: ViewProps & { className?: string; flat?: boolean }) {
  const { shadow } = useTheme();
  // A bg-* passed in replaces the white fill (two bg classes would fight, and the default wins).
  const fill = /(^|\s)bg-/.test(className) ? '' : 'bg-surface';
  return (
    <View
      className={`rounded-2xl border-3 border-outline p-4 ${fill} ${className}`}
      style={[flat ? null : shadow.card, style]}
      {...props}
    />
  );
}

export function SectionTitle({ children, action }: { children: string; action?: React.ReactNode }) {
  return (
    <View className="mb-2 mt-6 flex-row items-center justify-between">
      <Text className="text-xs font-bold uppercase tracking-widest text-muted">{children}</Text>
      {action}
    </View>
  );
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
const buttonClass: Record<ButtonVariant, string> = {
  primary: 'bg-mint border-3 border-outline',
  secondary: 'bg-surface border-3 border-outline',
  ghost: 'bg-transparent',
  danger: 'bg-pop border-3 border-outline',
};
const buttonText: Record<ButtonVariant, string> = {
  primary: 'text-on-accent',
  secondary: 'text-ink',
  ghost: 'text-accent',
  danger: 'text-on-accent',
};

/** Chunky button that sinks into its shadow while pressed, like a real key. */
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
  const { colors, shadow } = useTheme();
  const inactive = disabled || loading;
  const raised = variant !== 'ghost';
  const { pressed, handlers } = usePressed(props);
  return (
    <PressableScale
      accessibilityRole="button"
      accessibilityState={{ disabled: !!inactive, busy: loading }}
      disabled={inactive}
      scaleTo={raised ? 0.97 : 0.94}
      sink={raised ? shape.shadowSmall + 1 : 0}
      haptic={variant === 'primary' || variant === 'danger'}
      className={`min-h-[52px] flex-row items-center justify-center gap-2 rounded-xl px-5 ${buttonClass[variant]} ${
        inactive ? 'opacity-50' : ''
      } ${className}`}
      {...props}
      {...handlers}
      style={raised ? (pressed ? shadow.pressed : shadow.small) : null}>
      {loading ? <ActivityIndicator color={variant === 'secondary' ? colors.ink : colors['on-accent']} /> : icon}
      <Text className={`shrink text-center text-base font-bold ${buttonText[variant]}`}>{title}</Text>
    </PressableScale>
  );
}

/**
 * A tappable "sticker" (tiles, cards): shrinks and sinks into its hard shadow while pressed,
 * then bounces back. `shadowless` keeps the motion but no resting shadow (e.g. unselected chips).
 */
export function Sticker({
  className = '',
  shadowless = false,
  haptic = true,
  ...props
}: React.ComponentProps<typeof PressableScale> & { shadowless?: boolean }) {
  const { shadow } = useTheme();
  const { pressed, handlers } = usePressed(props);
  return (
    <PressableScale
      scaleTo={0.95}
      sink={shape.shadowSmall + 1}
      haptic={haptic}
      className={className}
      {...props}
      {...handlers}
      style={pressed || shadowless ? shadow.pressed : shadow.small}
    />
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
export function TextField({
  ref,
  label,
  error,
  prefix,
  hint,
  big = false,
  style,
  secureTextEntry,
  ...props
}: FieldProps) {
  const { colors } = useTheme();
  // A password field gets a 👁 button; it starts hidden.
  const [hidden, setHidden] = useState(true);
  return (
    <View className="mb-4">
      {label && <Text className="mb-1.5 text-sm font-semibold text-muted">{label}</Text>}
      <View
        className={`flex-row items-center rounded-xl border-3 bg-surface px-4 ${
          error ? 'border-danger' : 'border-outline'
        } ${big ? 'min-h-[76px]' : 'min-h-[54px]'}`}>
        {prefix && (
          <Text className={`mr-1 text-muted ${big ? 'text-4xl font-bold' : 'text-base font-semibold'}`}>{prefix}</Text>
        )}
        <TextInput
          ref={ref}
          placeholderTextColor={colors.faint}
          selectionColor={colors.accent}
          // min-w-0: on web an <input> refuses to shrink below its built-in width, which made the
          // big amount field push the whole screen sideways.
          className={`min-w-0 flex-1 text-ink ${big ? 'text-4xl' : 'text-base'}`}
          style={[{ fontFamily: big ? FONT.bold : FONT.medium, fontWeight: 'normal' }, style]}
          accessibilityLabel={label}
          {...props}
          secureTextEntry={secureTextEntry ? hidden : undefined}
        />
        {secureTextEntry && (
          <PressableScale
            scaleTo={0.8}
            hitSlop={12}
            accessibilityRole="button"
            accessibilityLabel={hidden ? 'Show password' : 'Hide password'}
            onPress={() => setHidden((h) => !h)}
            className="h-11 w-11 items-center justify-center">
            {hidden ? <Eye size={20} color={colors.muted} /> : <EyeOff size={20} color={colors.muted} />}
          </PressableScale>
        )}
      </View>
      {error ? (
        <Text className="mt-1 text-sm font-semibold text-danger">{error}</Text>
      ) : hint ? (
        <Text className="mt-1 text-sm text-muted">{hint}</Text>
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
  const { shadow } = useTheme();
  const { pressed, handlers } = usePressed({});
  return (
    <PressableScale
      accessibilityRole="button"
      accessibilityState={{ selected }}
      onPress={onPress}
      scaleTo={0.94}
      sink={shape.shadowSmall}
      {...handlers}
      className={`min-h-[44px] flex-row items-center gap-1.5 rounded-full border-3 border-outline px-4 ${
        selected ? 'bg-mint' : 'bg-surface'
      } ${className}`}
      style={pressed ? shadow.pressed : selected ? shadow.small : null}>
      {icon}
      <Text className={`text-sm font-semibold ${selected ? 'text-on-accent' : 'text-ink'}`}>{label}</Text>
    </PressableScale>
  );
}

export function Badge({ label, tone = 'neutral' }: { label: string; tone?: 'neutral' | 'warn' | 'danger' | 'ok' }) {
  const bg = { neutral: 'bg-raised', warn: 'bg-sun', danger: 'bg-pop', ok: 'bg-mint' }[tone];
  const text = tone === 'neutral' ? 'text-ink' : 'text-on-accent';
  return (
    <View className={`self-start rounded-full border-2 border-outline px-2 py-px ${bg}`}>
      <Text className={`text-[11px] font-bold ${text}`}>{label}</Text>
    </View>
  );
}

/** Shown wherever synthetic data is visible. */
export function DemoBadge() {
  return <Badge label="Demo data" tone="warn" />;
}

const BAR_FILL = { accent: 'mint', warn: 'sun', danger: 'pop' } as const;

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
      className="h-3.5 overflow-hidden rounded-full border-2 border-outline bg-raised"
      accessibilityRole="progressbar"
      accessibilityValue={{ min: 0, max: 100, now: Math.round(pct) }}>
      <Animated.View
        style={[{ height: '100%', backgroundColor: colors[BAR_FILL[tone]], borderRightWidth: pct > 0 && pct < 100 ? 2 : 0, borderColor: colors.outline }, fill]}
      />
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
    <View className="flex-row gap-1 rounded-xl border-3 border-outline bg-raised p-1">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <PressableScale
            key={o.value}
            accessibilityRole="button"
            accessibilityState={{ selected: active }}
            onPress={() => onChange(o.value)}
            scaleTo={0.92}
            haptic
            className={`min-h-[44px] flex-1 items-center justify-center rounded-lg ${
              active ? 'border-2 border-outline bg-mint' : ''
            }`}>
            <Pop trigger={active} only={active}>
              <Text className={`text-sm font-bold ${active ? 'text-on-accent' : 'text-muted'}`}>{o.label}</Text>
            </Pop>
          </PressableScale>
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
    <PressableScale
      accessibilityRole={onPress ? 'button' : undefined}
      disabled={disabled || !onPress}
      onPress={onPress}
      scaleTo={onPress && !disabled ? 0.97 : 1}
      className={`min-h-[60px] flex-row items-center gap-3 border-b-2 border-line px-1 py-3 ${
        disabled ? 'opacity-50' : ''
      }`}>
      {left}
      <View className="flex-1">
        <Text className="text-base font-semibold text-ink">{title}</Text>
        {subtitle && <Text className="mt-0.5 text-sm text-muted">{subtitle}</Text>}
      </View>
      {right}
    </PressableScale>
  );
}
